# Run the demos in a throwaway container: the agent's run_command tool executes real shell commands.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# docker build -t harness-demos .
# Keys come from your .env at run time (.dockerignore keeps it out of the image):
# docker run --rm -it --env-file .env harness-demos python demo1_agent/run_demo1.py
CMD ["python", "demo1_agent/run_demo1.py", "--mock", "demo1_agent/mock_script.json", "--approval", "deny"]
