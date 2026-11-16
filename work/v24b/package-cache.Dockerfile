ARG RUNTIME_IMAGE
FROM --platform=linux/amd64 ${RUNTIME_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONHASHSEED=2026 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data
WORKDIR /opt/lifemate
COPY runtime-requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r runtime-requirements.txt
COPY package/ package/
