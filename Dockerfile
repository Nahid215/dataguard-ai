FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY dataguard ./dataguard
RUN pip install --no-cache-dir .
RUN useradd --create-home guard
USER guard
EXPOSE 8000
CMD ["dataguard", "serve", "--host", "0.0.0.0", "--port", "8000"]
