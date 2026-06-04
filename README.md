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

insert into access_level(access_level_name) values('Analytics');
insert into access_level(access_level_name) values('Campaign Management');
insert into access_level(access_level_name) values('System Configuration');
insert into access_level(access_level_name) values('Report');
insert into access_level(access_level_name) values('User Management');
insert into access_level(access_level_name) values('Notifications');
insert into access_level(access_level_name) values('Feedback');

insert into organizations (name, organization_key, is_deleted) values('mialo', '5366f29b-ba53-484e-b427-1469ec2f33fb', false);
insert into stores(name, organization_id, store_key, is_deleted) values('store_1', 1, '3f9f7398-3ad6-4ad3-8633-e9a547d6df1c', false);
insert into stores(name, organization_id, store_key, is_deleted) values('store_2', 1, '96358867-b8bc-470d-ad20-451624f0bc4a', false);

insert into access(access_id, role_id, organization_id, store_id, access_level, permission) values(1,1,1,1,ARRAY[1,2,3,4,5,6,7],ARRAY[0,1,2,3]);
insert into access(access_id, role_id, organization_id, store_id, access_level, permission) values(1,1,1,2,ARRAY[1,2,3,4,5,6,7],ARRAY[0,1,2,3]);

insert into devices(name, device_key, store_id, is_deleted) values('d1', 'f99eb52e-b08d-4863-8a18-076fb03d4fd5', 1, false);
insert into camera(name, device_id, rtsp_url, store_id, is_deleted) values('mialo', 1, 'rtsp://admin:123456@192.168.20.85:554/', 1, false);
insert into zone(name, roi, camera_id, is_deleted) values('z1', '0,0,1920,1080', 1, false);

insert into zone_behaviours(id, name, code) values(1, 'Footfall', 'entry_exit');
insert into zone_behaviours(id, name, code) values(2, 'Dwell', 'dwell_time');
insert into zone_behaviours(id, name, code) values(3, 'Face Recognition', 'fr');
insert into zone_behaviours(id, name, code) values(4, 'Facial Emotion Recognition', 'fer');
insert into zone_behaviours(id, name, code) values(5, 'Demographics', 'age_n_gender');
insert into zone_behaviours(id, name, code) values(6, 'Staff Monitoring', 'person_classification');
insert into zone_behaviours(id, name, code) values(7, 'Person Presence', 'preson_presence');
insert into zone_behaviours(id, name, code) values(8, 'Shoe Trial', 'shoe_try');
insert into zone_behaviours(id, name, code) values(9, 'Billing Counter', 'billing_counter');

## zone_behaviour_assignment tables "config" column for each behaviour
behaviour_id - 1 - {"counter_line_1": [[537, 445], [1402, 311]], "counter_line_2": [[527, 580], [1436, 405]], "point_for_count": "center", "processing_flag": 0, "each_frame_proce
ssing": true}

behaviour_id - 2 - {"processing_flag": 0, "each_frame_processing": true, "minimum_time_threshold": 10}

behaviour_id - 3 - {"processing_flag": 1, "fr_check_skip_value": 2, "each_frame_processing": false}

behaviour_id - 4 - {"processing_flag": 1, "each_frame_processing": false} 

behaviour_id - 5 - {"processing_flag": 1, "each_frame_processing": false}

behaviour_id - 6 - {"processing_flag": 1, "each_frame_processing": false, "staff_interaction_flag": false}

```

For creating new organization with new user - Can acheived from the database insert statements

```

1. Create new organization
2. Create new stores
3. Create new user
4. Create new role
5. Create new user_role_mapping
6. Create new access

```

For creating the super admin - 

```
Create a new role for super admin
create new user for super admin
create user_role_mapping
create new access row/record with organization_id as Nune/null
```

Each unique role_id should have access to only one organization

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


Pyarmor -

	pyarmor obfuscate --recursive --with-license outer --src="app" --output=./app_secure/ main.py storage.py process_behaviours_data.py process_feedbacks.py register_face.py test.py to_run.py process_data.py
