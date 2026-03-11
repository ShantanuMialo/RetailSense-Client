import time
from threading import Thread
from twilio.rest import Client
import email
import ssl, smtplib
import logging
import ssl
import os
import config

ssl._create_default_https_context = ssl._create_unverified_context
logger = logging.getLogger(__name__)


class Notify:
    def __init__(self):
        self.client = None
        # _login_thread = Thread(target=self.login, args=())
        # _login_thread.start()

    def login(self):
        while self.client is None:
            try:
                self.client = Client('ACec27f35dcd709c5119d19ff65da29377', 'ff9468c79a7053cba2c2ea2c561eeba6')
            except Exception as e:
                self.client = None
                logger.exception('Failed Twilio login')
                time.sleep(10)

    # def send_whatsapp(self, number, message):
    #     try:
    #         logger.info(f'Sending twilio whatsapp message')
            
    #         self.client.messages.create(
    #             body=message,
    #             from_= '+14155238886',
    #             to=number
    #         )
    #         return True
    #     except Exception as e:
    #         print(f'[ERROR] {datetime.now()} : Failed sending twilio whatsapp message, {e}')
    #         return False

    def send_sms(self, number, message):
        try:
            logger.info('Sending twilio message')
            self.client.messages.create(
                body=message,
                from_='+17039621278',
                to=number
            )
            return True
        except Exception as e:
            logger.exception('Failed sending twilio message')
            return False
    
    def send_email(self, subject, reciever, body, attachment_files=[], bcc=None, cc=None):

        smtp_address = config.smtp_address
        smtp_port = config.smtp_port
        user_name = config.user_name
        password = config.email_password
        sender = config.email_sender

        message = email.message.EmailMessage()
        message['From'] = sender
        if type(reciever) is list:
            message['To'] = ', '.join(reciever)
        else:
            message['To'] = reciever
        message['Subject'] = subject
        message.set_content(body, subtype='html')

        if type(bcc) is list:
            message.add_header('Bcc', ', '.join(bcc))
        elif type(bcc) is str:
            message.add_header('Bcc', bcc)

        if type(cc) is list:
            message.add_header('Cc', ', '.join(cc))
        elif type(cc) is str:
            message.add_header('Cc', cc)

        try:

            if attachment_files:
                for attachment_file in attachment_files:#multiple attachements
                    with open(attachment_file, 'rb') as ap:
                        message.add_attachment(ap.read(), maintype='text', subtype='html',
                            filename=os.path.basename(attachment_file))


            # context = ssl.create_default_context()
            with smtplib.SMTP(smtp_address, smtp_port) as server:
                server.ehlo()
                # server.starttls(context=context)
                server.starttls()
                server.login(user_name, password)
                # server.sendmail(user_name, reciever, message.as_string())
                server.send_message(message)
            return True
        except Exception as e:
            logger.exception(f'Failed to send email-{e}')
            return False


if __name__ == '__main__':
    notify = Notify()

    # notify.send_sms('+919606829202', 'test')
    notify.send_email('Test', 'mahirmuhammed@gmail.com', 'test')