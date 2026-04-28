Use these files only -

    1-db-setup.yaml  

    2-app_v2.yaml  

    helper-pod.yaml

Instructions to follow - 


download oc
	curl -LO https://mirror.openshift.com/pub/openshift-v4/clients/ocp/latest/openshift-client-linux.tar.gz
	tar -xvf openshift-client-linux.tar.gz
	sudo mv oc /usr/local/bin/ # add to path
	sudo mv kubectl /usr/local/bin/ # add to path
	oc version
	
created the yaml files in the local system

login - get it from the openshift dashboard from the "copy login command"
	oc login --token=... --server= ...


start the containers
    ```
	oc apply -f 1-db-setup...yaml
		# it will create the psql conainer, and the pvc <- same as the volume in docker
	oc apply -f helper-pod.yaml -n retailsense
		# apply the helper pod to upload the models and other files inside the pvc which is used by retailsense_nc contianer
	oc cp ./frozen_models/ retailsense/upload-helper:/app/frozen_models/ # copy the models from local system to the pvc
	oc cp ./emotion_models/ retailsense/upload-helper:/app/emotion_models/
	oc rsh -n retailsense upload-helper # to go inside the container and check the files are there or not
	oc delete pod upload-helper -n retailsense # once uploaded, delete the pod
	
	oc create secret docker-registry dockerhub-secret \
	  --docker-server=https://index.docker.io/v1/ \
	  --docker-username=mialo \
	  --docker-password="$(read -s -p 'Docker Password: ' PASS; echo $PASS)" \
	  --docker-email=test@gmail.com \
	  -n retailsense
	  # to create the secret value for the mialo docker login to pull the retailsense_nc image from the docker hub
	 
	oc apply -f 2-run_app....yaml # to run the retailsenes_nc container
	oc get route -n retailsense # to get the url for the dashboard
	```

helper commands

	logs - 

        ```
		oc get pods -n retailsense -w # to check the status of the container is running or not
		oc describe pod retailsense-client-5c76885b54-z4wpj -n retailsense # to check the pod's detailed status
		oc logs retailsense-db-6f94484cb-m5dkq -n retailsense # check the logs from the container
	    ```

	delete - 

        ```
		oc delete deployment retailsense-db -n retailsense # delete the deployment
		oc delete pod upload-helper -n retailsense # delete the pod - same as deleting the contaniner
        ```

	check inside contianer - 

        ```
		oc rsh -n retailsense deployment/retailsense-db # to go inside the container and use psql command to open the db
			psql -U mialo -d postgres
			\c retailsense_server_new
			
		oc rsh -n retailsense upload-helper # to go inside the container
	    ```

	restart - 

        ```
		oc rollout restart deployment retailsense-client -n retailsense # to restart the deoloyment
		```

	pvc - 

        ```
		oc get pvc -n retailsense # list the pvc used
	    ```
