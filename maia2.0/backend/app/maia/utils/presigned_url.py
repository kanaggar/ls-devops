
def pre_signed_url_generator(s3_client, bucket, file_path, content_type, scope):
    if scope == 'download':
        return s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket, 'Key': file_path},
            ExpiresIn=3600
        )
    return s3_client.generate_presigned_url(
        'put_object',
        Params={'Bucket': bucket, 'Key': file_path, 'ContentType': content_type},
        ExpiresIn=3600
    )