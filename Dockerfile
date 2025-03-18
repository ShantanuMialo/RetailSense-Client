FROM tiangolo/uwsgi-nginx:python3.8

LABEL maintainer="Mialo"


# URL under which static (not modified by Python) files will be requested
# They will be served by Nginx directly, without being handled by uWSGI
ENV STATIC_URL /static
# Absolute path in where the static files wil be
ENV STATIC_PATH /app/static

# If STATIC_INDEX is 1, serve / with /static/index.html directly (or the static URL configured)
# ENV STATIC_INDEX 1
ENV STATIC_INDEX 0

# Make /app/* available to be imported by Python globally to better support several use cases like Alembic migrations.
ENV PYTHONPATH=/app

# update apt repository and install prerequisites 
RUN apt-get -y update && apt-get install -y freetds-dev freetds-bin unixodbc-dev tdsodbc
RUN apt-get install -y vim

RUN apt-get install tzdata
ENV TZ=Asia/Kolkata
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

RUN apt-get install libgl1-mesa-glx -y
RUN apt-get install libglib2.0-0 -y

# install python packages
COPY ./requirements.txt /app/requirements.txt
RUN pip3 install -r requirements.txt

# Add demo app
COPY ./app /app
#COPY ./app_secure /app
WORKDIR /app

# Move the base entrypoint to reuse it
RUN mv /entrypoint.sh /uwsgi-nginx-entrypoint.sh
# Copy the entrypoint that will generate Nginx additional configs
COPY entrypoint-http.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Open port
ENV LISTEN_PORT 9990
EXPOSE 9990

#Set certificates
COPY cert.pem /etc/ssl/certs/cert.pem
COPY key.pem /etc/ssl/private/key.pem

# UWSGI variables
# ENV UWSGI_CHEAPER 0
# ENV UWSGI_PROCESSES 1
# ENV UWSGI_MASTER 0


ENTRYPOINT ["/entrypoint.sh"]

# Run the start script provided by the parent image tiangolo/uwsgi-nginx.
# It will check for an /app/prestart.sh script (e.g. for migrations)
# And then will start Supervisor, which in turn will start Nginx and uWSGI
CMD ["/start.sh"]
