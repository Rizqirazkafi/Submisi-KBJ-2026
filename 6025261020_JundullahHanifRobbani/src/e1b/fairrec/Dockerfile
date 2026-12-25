# Container image of fair-recommender, the custom VPA recommender.
# Build from the directory e1b/, because the two source files are copied from there:
#   docker build -f fairrec/Dockerfile -t docker.io/fairvpa/fair-recommender:v6 .
# The tag has to match the image named in fairrec/deploy.yaml (v6). That Deployment uses imagePullPolicy
# Never, so the image has to be loaded onto the node, for example with `kind load docker-image`.

# The recommender needs only the Python standard library.
FROM python:3.12-alpine
WORKDIR /app

# policies.py and fair_recommender.py are placed in the same directory, from which the recommender
# imports policies.
COPY policies.py fairrec/fair_recommender.py /app/

# Run with the unprivileged numeric UID 65534, not as root.
USER 65534

# -u: unbuffered output, so that every JSON log line reaches the container log at once.
ENTRYPOINT ["python3", "-u", "/app/fair_recommender.py"]
