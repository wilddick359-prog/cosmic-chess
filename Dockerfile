# Космические Шахматы — контейнер для хостинга (Hugging Face Spaces, Docker SDK).
# Сервер на чистой стандартной библиотеке Python — ничего доустанавливать не нужно.
FROM python:3.12-slim

# Hugging Face Spaces запускает контейнер от пользователя с UID 1000
RUN useradd -m -u 1000 user

USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1

WORKDIR /home/user/app
COPY --chown=user . /home/user/app

EXPOSE 7860
CMD ["python", "net_server.py", "7860"]
