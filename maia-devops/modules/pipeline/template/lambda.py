import json
import boto3


def lambda_handler(event, context):
  codepipeline = boto3.client('codepipeline')
  cloudfront = boto3.client('cloudfront')

  job_id = event['CodePipeline.job']['id']

  try:
    user_params = json.loads(
      event['CodePipeline.job']['data']['actionConfiguration']['configuration']['UserParameters']
    )

    cloudfront.create_invalidation(
      DistributionId=user_params['distributionId'],
      InvalidationBatch={
        'Paths': {
          'Quantity': len(user_params['objectPaths']),
          'Items': user_params['objectPaths'],
        },
        'CallerReference': event['CodePipeline.job']['id']
      }
    )
  except Exception as err:
    codepipeline.put_job_failure_result(
      jobId=job_id,
      failureDetails={
        'type': 'JobFailed',
        'message': str(err)
      }
    )
  else:
    codepipeline.put_job_success_result(
      jobId=job_id
    )
