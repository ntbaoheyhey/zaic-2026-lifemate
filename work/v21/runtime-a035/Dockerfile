FROM --platform=linux/amd64 lifemate-runtime:v21-qwen3-2507
COPY runtime-constraints.txt /tmp/v21-best-constraints.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: -c /tmp/v21-best-constraints.txt flash-linear-attention==0.6.0 fla-core==0.6.0
RUN python -c "import importlib.metadata as m; assert m.version('flash-linear-attention') == m.version('fla-core') == '0.6.0'"
