ARG RUNTIME_IMAGE
FROM --platform=linux/amd64 ${RUNTIME_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONHASHSEED=2026 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0 LIFEMATE_DATA_ROOT=/data
WORKDIR /opt/lifemate
COPY runtime-requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r runtime-requirements.txt
WORKDIR /code
COPY package/ package/
COPY ["config/controller.json", "config/controller.json"]
COPY ["Dockerfile", "Dockerfile"]
COPY release.json runtime-requirements.txt ./
COPY predict.sh start_jupyter.sh predict_notebook.ipynb README.md ./
COPY training_code/ training_code/
COPY qualification/ qualification/
RUN mkdir -p /result && chmod 755 /code/predict.sh /code/start_jupyter.sh
EXPOSE 9777
ENTRYPOINT []
CMD ["bash", "/code/predict.sh"]
