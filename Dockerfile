FROM python:3.13-alpine
RUN apk add --no-cache tzdata && adduser -D recap && mkdir -p /app/output /projects /fl && chown recap /app/output
WORKDIR /app
COPY *.py *.html ./
ENV PYTHONUNBUFFERED=1 FL_RECAP_FOLDERS=/projects FL_RECAP_DATA=/fl
USER recap
EXPOSE 8080
CMD ["python", "recap.py", "--serve", "8080"]
