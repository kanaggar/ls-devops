import boto3
import sys
from awsglue.utils import getResolvedOptions

args = getResolvedOptions(sys.argv, ['sender_email', 'recipient_email'])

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

# Example usage
sender_email = args['sender_email']
recipient_email = args['recipient_email']
v_recipient_email = recipient_email.strip("[]").split(",")
print(v_recipient_email)
subject = 'JDE_SCAR_Completed_Successfully'
body = 'Hi Margaret, \n\nJDE SCAR job completed successfully.\n\nThanks and Regards\nAWS Team.'

send_email(sender_email, v_recipient_email, subject, body)