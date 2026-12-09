FROM python:3.11-slim
WORKDIR /work
COPY . .
ENTRYPOINT ["python", "-B", "-m", "stepbench"]
CMD ["publisher"]
