# import sys
# import json
# import boto3
# from boto3.dynamodb.conditions import Key, Attr
# from awsglue.utils import getResolvedOptions
#
#
# def scan_dynamodb_table(filter_expression, dynamodb_table_name):
#     try:
#         dynamodb = boto3.resource('dynamodb')
#         dynamodb_table = dynamodb.Table(dynamodb_table_name)
#         response = dynamodb_table.scan(
#             FilterExpression=filter_expression,
#         )
#         response_code = response['ResponseMetadata']['HTTPStatusCode']
#         data = response['Items']
#         print("From INITIAL Phase of Pagination, Number of records:", len(data))
#
#         while 'LastEvaluatedKey' in response:
#             response = dynamodb_table.scan(
#                 ExclusiveStartKey=response['LastEvaluatedKey'],
#                 FilterExpression=filter_expression,
#             )
#             response_code = response['ResponseMetadata']['HTTPStatusCode']
#             print("response_code:", response_code)
#             if response_code != 200:
#                 raise RuntimeError(
#                     "scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200 ")
#
#             print("Current Phase of Pagination, Number of records:", len(response['Items']))
#             data.extend(response['Items'])
#
#         records = data
#         print("After FULL Phase of Pagination, Number of records:", len(records))
#         return response_code, records
#     except Exception as e:
#         print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
#         raise e
#
#
# def read_items_file(s3_uri):
#     s3 = boto3.client('s3')
#     bucket = s3_uri.split('/')[2]
#     key = '/'.join(s3_uri.split('/')[3:])
#     print(bucket, key)
#     response = s3.get_object(Bucket=bucket, Key=key)
#     items = json.loads(response['Body'].read().decode('utf-8'))
#     return items
#
#
# args = getResolvedOptions(sys.argv, ['JOB_NAME', 'DYNAMODB_TABLE_NAME', 'S3_URI_OF_ITEM_JSON_FILE', 'ITEM_PARTITION_KEY', 'ITEM_SORT_KEY'])
# dynamo_db_table_name = args['DYNAMODB_TABLE_NAME']
# s3_uri_of_item_json_file = args['S3_URI_OF_ITEM_JSON_FILE']
# job_name = args['JOB_NAME']
# item_partition_key = args['ITEM_PARTITION_KEY']
# item_sort_key = args['ITEM_SORT_KEY']
#
# items = read_items_file(s3_uri_of_item_json_file)
#
# # iterate over items and read partition key and sort key and update or insert the item in dynamodb
# dynamodb = boto3.resource('dynamodb')
# dynamodb_table = dynamodb.Table(dynamo_db_table_name)
#
# for item in items:
#     partition_key_value = item[item_partition_key]
#     sort_key_value = item[item_sort_key]
#     # Update or insert the item
#     dynamodb_table.put_item(Item=item)
#     print(f"Upserted item with {item_partition_key}: {partition_key_value} and {item_sort_key}: {sort_key_value}")
#
#
# print(items)
