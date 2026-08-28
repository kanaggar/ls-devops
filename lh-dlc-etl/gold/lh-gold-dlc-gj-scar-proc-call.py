import sys
from awsglue.utils import getResolvedOptions
import boto3
import json
import utility_modules
import pandas as pd
import psycopg2

args=getResolvedOptions(sys.argv,['SSM_PARAMETER_NAME','secret_name','recipient_email','sender_email'])
proc_data=['supplychain.scarprocedure4','supplychain.scar_proc1','supplychain.scarprocedure3','supplychain.scarprocedure2','supplychain.scarprocedure5']


def get_secret(secret_name):
    session=boto3.session.Session()
    client=session.client('secretsmanager')
    try:
        response=client.get_secret_value(SecretId=secret_name)
        secret=json.loads(response['SecretString'])
        return secret
    except Exception as e:
        print(f"Error retrieving secret:{e}")
        raise

def send_email(sender_email, recipient_email, subject, body):
    """
    Sends an email using Amazon SES.

    Args:
        sender_email (str): The sender's email address.
        recipient_email (str): The recipient's email address.
        subject (str): The email subject.
        body (str): The email body.
    """

    # Create an SES client
    client = boto3.client('ses')

    # Construct the email message
    message = {
        'Subject': {
            'Data': subject
        },
        'Body': {
            'Text': {
                'Data': body
            }
        }
    }

    # Send the email
    try:
        response = client.send_email(
            Source=sender_email,
            Destination={
                'ToAddresses': recipient_email
            },
            Message=message
        )

        print(f"Email sent successfully: {response}")
    except Exception as e:
        print(f"Failed to send email: {e}")


secret=get_secret(args['secret_name'])
db_user=secret['username']
db_password=secret['password']
v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
sender_email = args['sender_email']
recipient_email = args['recipient_email']

host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
connection=psycopg2.connect(host=host,user=db_user,password=db_password,database=dbname,port=port)
cursor=connection.cursor()

for stored_procedure_name in proc_data:
    try:
        print(stored_procedure_name)
        cursor.execute(f'call {stored_procedure_name}()')
        connection.commit()
        subject = 'Scar Procedure Alert'
        body = f'Hi Team, {stored_procedure_name} completed successfully'
        send_email(sender_email,recipient_email.split(','), subject, body)
    except Exception as e:
        subject = 'Scar Procedure Call Failed'
        body = f'Hi Team, Scar Procedure {stored_procedure_name} Failed due to {e}.'
        send_email(sender_email,recipient_email.split(','), subject, body)

connection.close()