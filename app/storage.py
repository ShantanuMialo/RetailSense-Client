import datetime
import storage_config

try:
    import boto3
    from botocore.client import Config
    from botocore.exceptions import ClientError
except:
    pass

try:
    from azure.storage.blob import generate_container_sas, ContainerSasPermissions
except:
    pass


class Azure():

    def __init__(self):
        self.account_name = "frsystem" # for azure
        self.account_key = "Uf0FUEuhcTTLv5QgwGI+WuyiWEnWIu3UeLwp4O/nX8R7EKh6/jKxDHcZvw6Zf3ts8c1VRpS/gMEV+AStGtwVGg=="

    #for aws
    #"gatebotstorage"
    #"dqFwS236TU5axnqLNI7v/0jdrJkXOZeaJwX2umiBKZhSz9wznhfrFa/EZVtMvPFQh3tJbtFvZQ3JBufD7ljoWQ=="

    # using generate_container_sas
    def get_image_url(self, image_name, thumbnail=True):
        if not image_name:
            return response

        if thumbnail:
            container_name = storage_config.THUMBS_CONT_NAME
        else:
            container_name = storage_config.IMG_CONT_NAME
            
        container_sas_token = generate_container_sas(
            account_name=self.account_name,
            container_name=container_name,
            account_key=self.account_key,
            permission=ContainerSasPermissions(read=True),
            expiry=datetime.datetime.utcnow() + datetime.timedelta(hours=1)
        )
        blob_url_with_container_sas_token = f"https://{self.account_name}.blob.core.windows.net/{container_name}/{image_name}?{container_sas_token}"
        return blob_url_with_container_sas_token

    def get_container_sas_token(self,container_name="gatebot"):
        container_name = "gatebot"
        container_sas_token = generate_container_sas(
            account_name=self.account_name,
            container_name=container_name,
            account_key=self.account_key,
            permission=ContainerSasPermissions(read=True),
            expiry=datetime.datetime.utcnow() + datetime.timedelta(hours=1)
        )

        return container_sas_token


class AWS():

    def __init__(self):
        self.boto_client = boto3.client('s3',
                                        aws_access_key_id=storage_config.AWS_ACCESS_KEY_ID,
                                        aws_secret_access_key=storage_config.AWS_SECRET_ACCESS_KEY,
                                        region_name=storage_config.REGION,
                                        config=Config(s3={'addressing_style': 'path'}, signature_version='s3v4'))

    def get_image_url(self, image_name, thumbnail = True, plate=False):
        response = ''

        if not image_name:
            return response

        if plate:
            response = self.boto_client.generate_presigned_url('get_object', \
                Params={'Bucket': storage_config.IMG_CONT_NAME, 'Key': f'Plates/{image_name}'}, ExpiresIn=3600)
            return response

        if thumbnail:
            response = self.boto_client.generate_presigned_url('get_object', \
                Params={'Bucket': storage_config.IMG_CONT_NAME, 'Key': f'Thumb/{image_name}'}, ExpiresIn=3600)
        else:
            response = self.boto_client.generate_presigned_url('get_object', \
                Params={'Bucket': storage_config.IMG_CONT_NAME, 'Key': f'{image_name}'}, ExpiresIn=3600)

        return response


class Local():

    def __init__(self):
        self.img_path = "/img/data/img/"
        self.live_img_path = "/img/data/live_snapshot/"

    def get_image_url(self, image_name, thumbnail = True, plate=False):
        response = ''
        if not image_name:
            return response

        if thumbnail:
            response = self.img_path+image_name
        else:
            response = self.img_path+image_name

        return response
    
    def get_live_snapshot(self, image_name):
        response = ''
        if not image_name:
            return response
        
        response = self.live_img_path+image_name

        return response


class Storage():

    def __init__(self):
        self.storage_type = storage_config.STORAGE_TYPE

    def storage_class(self):
        if self.storage_type == "aws":
            storage = AWS()
        elif self.storage_type == 'azure':
            storage = Azure() 
        elif self.storage_type == 'local':
            storage = Local()
        
        return storage
 
