To Run the network client - docker command - 

```

sudo docker run -d --name client -p 9990:80 --add-host=host.docker.internal:172.17.0.1 -e DATABASE_URL=postgresql://mialo:admin123@host.docker.internal:5432/retailsense_client -v /home/mialo/docker/client/data/:/app/data/ mialo/retailsense_device:client_v2

```

1. the "DATABASE_URL" is the env parameter

2. --add-host=host.docker.internal:172.17.0.1
the ip address 172.17.0.1 is realted to docker gateway - to check use this command - `sudo docker network ls` and then `sudo docker network inspect bridge`
WARNING: do not use the other ip address assigned with the host machine, reason - it might take time to get the responses.

4. -p 9990:80 - the server will run on 9990 on host machine


Docker-compose file - 

```

version: "2.3"
services:
  db:
    container_name: db
    image: postgres:15.3
    restart: always
    ports:
      - 0.0.0.0:5432:5432
    environment:
      POSTGRES_USER: 'mialo'
      POSTGRES_PASSWORD: 'admin123'
    volumes:
      - ./postgresql/data/:/var/lib/postgresql/data/

  client:
    container_name: client
    restart: unless-stopped
    image: mialo/retailsense:presitge_client
    network_mode: host
    ports:
      - 0.0.0.0:9990:9990
    volumes:
      - ./client/data/:/app/data/
      - ./app/license.lic:/app/license.lic
    depends_on:
      - "db"
    environment:
      - DATABASE_URL=postgresql://mialo:admin123@0.0.0.0:5432/retailsense_client

```

database creation - in psql

```

\c retailsense_client
super admin - 
insert into "user"(username, password, name, session_time) values('admin','$5$rounds=535000$WhDTRnc6Y.yy841Y$3faIVyvdtPBHIe0X3jBneTiiwhKHn8rJ8WFOZj88jX0', 'admin', 10);
insert into role(role_name) values('mialo_admin');
insert into user_role_mapping(user_id,role_id) values(1,1);

insert into access_level(access_level_name) values('Zone Management');
insert into access_level(access_level_name) values('Dwell Management');
insert into access_level(access_level_name) values('Footfall Management');
insert into access_level(access_level_name) values('Manned Management');
insert into access_level(access_level_name) values('Heat');
insert into access_level(access_level_name) values('User Management');
insert into access_level(access_level_name) values('Reports');
insert into access_level(access_level_name) values('Configuration');

insert into access(role_id,access_level,permission) values(1,ARRAY[1,2,3,4,5,6,7,8],ARRAY[0]);

insert into organizations (name, organization_key) values('mialo', '5366f29b-ba53-484e-b427-1469ec2f33fb');
insert into stores(name, organization_id, store_key) values('store_1', 1, '3f9f7398-3ad6-4ad3-8633-e9a547d6df1c');
insert into stores(name, organization_id, store_key) values('store_2', 1, '96358867-b8bc-470d-ad20-451624f0bc4a');

insert into devices(name, device_key, store_id) values('d1', 'f99eb52e-b08d-4863-8a18-076fb03d4fd5', 1);
insert into camera(name, device_id, rtsp_url, store_id) values('mialo', 1, 'rtsp://admin:123456@192.168.20.85:554/', 1);
insert into zone_category(zone_name) values('footfall_zone');
insert into zone(zone_name, zone_category_id, roi, store_id, camera_id) values('zone_1', 1, '[50, 0, 900, 1080]', 1, 1);


insert into dwell_zone_category(name) values('Cash Counter');
insert into dwell_zone_category(name) values('Waiting Area');
insert into dwell_zone_category(name) values('Service Area');
insert into dwell_zone_category(name) values('Shopping Area');
insert into dwell_zone_category(name) values('Tables');

```

For adding feedback question in the database-

```

insert into feedback_questions(rating_id,question) values(1, 'The staff is not cooperative');
insert into feedback_questions(rating_id,question) values(1, 'The store layout is confusing');
insert into feedback_questions(rating_id,question) values(1, 'Product availability is limited');
insert into feedback_questions(rating_id,question) values(1, 'Prices are too high for the quality');
insert into feedback_questions(rating_id,question) values(1, 'The checkout process is slow and inefficient');

insert into feedback_questions(rating_id,question) values(2, 'The staff was unhelpful');
insert into feedback_questions(rating_id,question) values(2, 'The environment was uncomfortable');
insert into feedback_questions(rating_id,question) values(2, 'Limited product variety');
insert into feedback_questions(rating_id,question) values(2, 'Checkout process was slow');
insert into feedback_questions(rating_id,question) values(2, 'Pricing did not match the quality');

insert into feedback_questions(rating_id,question) values(3, 'It was average');
insert into feedback_questions(rating_id,question) values(3, 'Nothing stood out');
insert into feedback_questions(rating_id,question) values(3, 'Just okay, nothing remarkable');
insert into feedback_questions(rating_id,question) values(3, 'Neither good nor bad');
insert into feedback_questions(rating_id,question) values(3, 'Indifferent experience');

insert into feedback_questions(rating_id,question) values(4, 'Helpful staff');
insert into feedback_questions(rating_id,question) values(4, 'Good product variety');
insert into feedback_questions(rating_id,question) values(4, 'Reasonable prices');
insert into feedback_questions(rating_id,question) values(4, 'Comfortable environment');
insert into feedback_questions(rating_id,question) values(4, 'Efficient checkout process');

insert into feedback_questions(rating_id,question) values(5, 'Excellent customer service');
insert into feedback_questions(rating_id,question) values(5, 'Wide variety of products');
insert into feedback_questions(rating_id,question) values(5, 'Great value for the price');
insert into feedback_questions(rating_id,question) values(5, 'Clean and organized store');
insert into feedback_questions(rating_id,question) values(5, 'Fast and smooth checkout');

```

WhisperX Installation

```
sudo apt update && sudo apt install ffmpeg

pip install setuptools-rust

pip install pyannote.audio

pip3 install pydub

pip3 install librosa

pip3 install moviepy

pip install filetype

pip install ollama

pip install -U openai-whisper
```


Currently working - 

    Dockerfiles:
		currently in testing to optimize the docker image size

	        	Dockerfile_with_whisperX_cpu

	        	requirements_with_whisperX_cpu.txt
		
			Dockerfile_gpu_server


	for docker image build with whisperX, use Dockerfile_with_whisperX
 
	for docker image build without whisperX, the default, use Dockerfile_default 

