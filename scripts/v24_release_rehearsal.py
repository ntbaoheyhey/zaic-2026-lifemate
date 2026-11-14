"""Optional model callables for CPU rehearsal of the real release execution path.

Pass functools.partial(ReleaseSample, asr=asr, llm=llm) to ReleaseWatchdog.
Callbacks must be importable module-level callables for multiprocessing spawn.
The normal entrypoint never supplies them; input rows cannot enable this hook.
These adapters exercise orchestration, not model generation or token counting.
"""

from pathlib import Path
from types import SimpleNamespace

from v22_release_asr import BatchedASR


class CallableASR(BatchedASR):
    release_audio = True

    def __init__(self, callback):
        self.callback = callback
        self.begin_sample([])

    def decode(self, paths, deadline, context):
        return self.callback([Path(path) for path in paths])


class CallableBackend:
    def __init__(self, callback):
        self.callback = callback
        # Select the same native JSON tool-call parser as Qwen3-2507.
        # No tokenizer/model is loaded or impersonated for token-budget tests.
        self.tokenizer = SimpleNamespace(
            chat_template='<tool_call>{"name": name, "arguments": args}</tool_call>'
        )

    def start_sample(self):
        pass

    def complete(self, messages, max_tokens, deadline, tools=None):
        return self.callback(messages, max_tokens, deadline, tools=tools)
