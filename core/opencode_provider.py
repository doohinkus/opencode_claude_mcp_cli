import json
import os
from openai import OpenAI


class _ContentBlock:
    def __init__(self, type, text="", id="", name="", input=None):
        self.type = type
        self.text = text
        self.id = id
        self.name = name
        self.input = input or {}


class _LlmResponse:
    def __init__(self, content, stop_reason, model=""):
        self.content = content
        self.stop_reason = stop_reason
        self.model = model


class OpenCodeProvider:
    def __init__(self, model: str):
        base_url = os.getenv("OPENCODE_BASE_URL", "")
        api_key = os.getenv("OPENCODE_API_KEY", "")
        assert base_url, "OPENCODE_BASE_URL is required"
        assert api_key, "OPENCODE_API_KEY is required"
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    def add_user_message(self, messages: list, message):
        messages.append({"role": "user", "content": message})

    def add_assistant_message(self, messages: list, message):
        messages.append({"role": "assistant", "content": message.content})

    def text_from_message(self, message):
        texts = []
        for block in message.content:
            if hasattr(block, "type") and block.type == "text":
                texts.append(block.text)
            elif isinstance(block, dict) and block.get("type") == "text":
                texts.append(block["text"])
        return "\n".join(texts)

    def chat(
        self,
        messages,
        system=None,
        temperature=1.0,
        stop_sequences=None,
        tools=None,
        thinking=False,
        thinking_budget=1024,
    ):
        if stop_sequences is None:
            stop_sequences = []

        openai_messages = self._convert_messages(messages)
        openai_tools = self._convert_tools(tools) if tools else None

        if system:
            openai_messages.insert(0, {"role": "system", "content": system})

        params = {
            "model": self.model,
            "messages": openai_messages,
            "temperature": temperature,
            "max_tokens": 8000,
        }
        if stop_sequences:
            params["stop"] = list(stop_sequences)
        if openai_tools:
            params["tools"] = openai_tools

        response = self.client.chat.completions.create(**params)
        return self._convert_response(response)

    def _convert_messages(self, messages):
        openai_msgs = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            if role == "user":
                if isinstance(content, str):
                    openai_msgs.append({"role": "user", "content": content})
                elif isinstance(content, list):
                    text_parts = []
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "tool_result":
                            openai_msgs.append({
                                "role": "tool",
                                "tool_call_id": block["tool_use_id"],
                                "content": block["content"],
                            })
                        elif isinstance(block, dict) and block.get("type") == "text":
                            text_parts.append(block["text"])
                        elif hasattr(block, "type") and block.type == "text":
                            text_parts.append(block.text)
                    if text_parts:
                        openai_msgs.append({"role": "user", "content": "\n".join(text_parts)})

            elif role == "assistant":
                if isinstance(content, str):
                    openai_msgs.append({"role": "assistant", "content": content})
                elif isinstance(content, list):
                    text_parts = []
                    tool_calls = []
                    for block in content:
                        if isinstance(block, dict):
                            if block.get("type") == "text":
                                text_parts.append(block["text"])
                            elif block.get("type") == "tool_use":
                                tool_calls.append({
                                    "id": block["id"],
                                    "type": "function",
                                    "function": {
                                        "name": block["name"],
                                        "arguments": json.dumps(block["input"]),
                                    },
                                })
                        elif hasattr(block, "type"):
                            if block.type == "text":
                                text_parts.append(block.text)
                            elif block.type == "tool_use":
                                tool_calls.append({
                                    "id": block.id,
                                    "type": "function",
                                    "function": {
                                        "name": block.name,
                                        "arguments": json.dumps(block.input),
                                    },
                                })
                    assistant_msg = {"role": "assistant"}
                    if text_parts:
                        assistant_msg["content"] = "\n".join(text_parts)
                    else:
                        assistant_msg["content"] = None
                    if tool_calls:
                        assistant_msg["tool_calls"] = tool_calls
                    openai_msgs.append(assistant_msg)

        return openai_msgs

    def _convert_tools(self, tools):
        openai_tools = []
        for tool in tools:
            if isinstance(tool, dict):
                openai_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool.get("name", ""),
                        "description": tool.get("description", ""),
                        "parameters": tool.get("input_schema", {}),
                    },
                })
            elif hasattr(tool, "name"):
                openai_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": getattr(tool, "description", ""),
                        "parameters": getattr(tool, "inputSchema", {}),
                    },
                })
        return openai_tools

    def _convert_response(self, response):
        choice = response.choices[0]
        message = choice.message
        finish = choice.finish_reason

        if finish == "tool_calls":
            stop_reason = "tool_use"
        elif finish == "stop":
            stop_reason = "end_turn"
        elif finish == "length":
            stop_reason = "max_tokens"
        else:
            stop_reason = finish or "end_turn"

        blocks = []
        if message.content:
            blocks.append(_ContentBlock(type="text", text=message.content))
        if message.tool_calls:
            for tc in message.tool_calls:
                blocks.append(_ContentBlock(
                    type="tool_use",
                    id=tc.id,
                    name=tc.function.name,
                    input=json.loads(tc.function.arguments),
                ))

        return _LlmResponse(content=blocks, stop_reason=stop_reason, model=self.model)
