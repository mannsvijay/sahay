# Sahay backend for a Hugging Face Docker Space (listens on 7860)
FROM python:3.12-slim
ARG WITH_ML=0
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=7860 HOME=/home/user
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY --chown=user requirements*.txt ./
RUN pip install -r requirements.txt && if [ -f requirements-ml.txt ] && [ "$WITH_ML" = "1" ]; then pip install -r requirements-ml.txt; fi
COPY --chown=user app ./app
USER user
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--proxy-headers", "--forwarded-allow-ips=*"]
