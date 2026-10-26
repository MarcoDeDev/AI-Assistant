import json
from collections.abc import Sequence

from openai import (
    APIConnectionError,
    AuthenticationError,
    OpenAI,
    OpenAIError,
    RateLimitError,
    omit,
)
from openai.types.chat import (
    ChatCompletionMessageParam,
    ChatCompletionToolParam,
)
from openai.types.chat.chat_completion_message_function_tool_call import (
    ChatCompletionMessageFunctionToolCall,
)

from app.domain.conversation import Message, MessageRole
from app.llm.base import BaseLLM
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMConnectionError,
    LLMRateLimitError,
    LLMUnknownError,
)
from app.llm.llm_response import (
    LLMContent,
    LLMResponse,
    TextContent,
)
from app.llm.tool_call import ToolCall
from app.llm.tool_definition import ToolDefinition


class OpenAILLM(BaseLLM):

    def __init__(
        self,
        client: OpenAI,
        model: str,
    ) -> None:
        self._client = client
        self._model = model

    def generate(
        self,
        messages: Sequence[Message],
        *,
        tools: Sequence[ToolDefinition] = (),
    ) -> LLMResponse:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    self._to_openai_message(message)
                    for message in messages
                ],
                tools=(
                    [
                        self._to_openai_tool(tool)
                        for tool in tools
                    ]
                    if tools
                    else omit
                ),
            )

        except AuthenticationError as error:
            raise LLMAuthenticationError() from error

        except RateLimitError as error:
            raise LLMRateLimitError() from error

        except APIConnectionError as error:
            raise LLMConnectionError() from error

        except OpenAIError as error:
            raise LLMUnknownError() from error

        message = response.choices[0].message

        usage = response.usage

        if usage is None:
            raise LLMUnknownError()

        content: list[LLMContent] = []

        if message.content is not None:
            content.append(
                TextContent(
                    text=message.content,
                )
            )

        for tool_call in message.tool_calls or ():
            if not isinstance(
                tool_call,
                ChatCompletionMessageFunctionToolCall,
            ):
                raise LLMUnknownError()

            content.append(
                self._to_tool_call(tool_call)
            )

        if not content:
            content.append(
                TextContent(text="")
            )

        return LLMResponse(
            content=tuple(content),
            model=response.model,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
            finish_reason=(
                response.choices[0].finish_reason
                or "unknown"
            ),
        )

    @staticmethod
    def _to_openai_message(
        message: Message,
    ) -> ChatCompletionMessageParam:
        if message.role is MessageRole.USER:
            return {
                "role": "user",
                "content": message.content,
            }

        if message.role is MessageRole.ASSISTANT:
            return {
                "role": "assistant",
                "content": message.content,
            }

        raise LLMUnknownError()

    @staticmethod
    def _to_openai_tool(
        tool: ToolDefinition,
    ) -> ChatCompletionToolParam:
        if tool.description is None:
            return {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "parameters": dict(tool.parameters),
                },
            }

        return {
            "type": "function", 
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": dict(tool.parameters),
            },
        }

    @staticmethod
    def _to_tool_call(
        tool_call: ChatCompletionMessageFunctionToolCall,
    ) -> ToolCall:
        try:
            arguments = json.loads(
                tool_call.function.arguments
            )

            if not isinstance(arguments, dict):
                raise ValueError(
                    "Tool call arguments must be a JSON object."
                )

            return ToolCall(
                id=tool_call.id,
                name=tool_call.function.name,
                arguments=arguments,
            )

        except (TypeError, ValueError) as error:
            raise LLMUnknownError() from error