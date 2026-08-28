import boto3

boto3.setup_default_session(profile_name='lifescan-prod')
client = boto3.client('cloudformation', region_name="us-east-1")

for stack in client.describe_stacks()['Stacks']:

    if stack['StackName'] == 'vpc-nat-gateway-eips':
        print("omitting stack {}".format(stack['StackName']))
        continue

    if stack['StackName'] == 'ModOps-CWAlarms':
        print("omitting stack {}".format(stack['StackName']))
        continue

    print("deleting {}".format(stack['StackName']))
    client.delete_stack(StackName=stack['StackName'])
