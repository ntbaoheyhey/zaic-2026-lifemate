FROM --platform=linux/amd64 python:3.13.16-slim-bookworm@sha256:17cbbc787c42807b179b559a5356f87804f01812cbcabd57f2becd3605ce65cd AS python-runtime
FROM --platform=linux/amd64 nvidia/cuda:13.0.2-cudnn-runtime-ubuntu24.04@sha256:4d242f206abc4b9588a6506cce2d88932cc879849395aae3785075179718cc49
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/input
WORKDIR /opt/lifemate
COPY gate-constraints.txt ./
COPY --from=python-runtime /usr/local/ /usr/local/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libexpat1 libffi8 libssl3t64 libbz2-1.0 liblzma5 zlib1g libsqlite3-0 libreadline8t64 libncursesw6 libuuid1 && rm -rf /var/lib/apt/lists/* && ldconfig
RUN python -m pip install --no-cache-dir --only-binary=:all: -c gate-constraints.txt torch==2.11.0+cu130 --index-url https://download.pytorch.org/whl/cu130 --extra-index-url https://pypi.org/simple
RUN python -m pip uninstall -y causal-conv1d && python -m pip install --no-cache-dir --only-binary=:all: -c gate-constraints.txt transformers==5.13.0 tokenizers==0.22.2 accelerate==1.12.0 numpy==2.1.3 huggingface-hub==1.10.1 peft==0.21.2 safetensors==0.8.0
RUN python -c "import platform,torch,transformers,peft; from transformers import Qwen3ForCausalLM; assert platform.python_version()=='3.13.16'; assert torch.__version__=='2.11.0+cu130'; assert torch.version.cuda=='13.0'; assert transformers.__version__=='5.13.0'; assert peft.__version__=='0.21.2'; print('v21 runtime imports pass')"
