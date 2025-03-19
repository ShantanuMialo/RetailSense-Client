FROM tiangolo/uwsgi-nginx-flask:python3.9

RUN apt-get update
RUN apt-get install -y vim libgl1-mesa-glx

COPY ./requirements.txt /var/www/requirements.txt
RUN pip install --no-cache-dir -r /var/www/requirements.txt

COPY ./app /app

WORKDIR /app

