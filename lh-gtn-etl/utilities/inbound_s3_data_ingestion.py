import sys
import logging
import datetime
import boto3
import json
#from awsglue.utils import getResolvedOptions
from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key, Attr
import utility_modules

## @params: [JOB_NAME]
#args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])



def get_objects_name_n_filemodified_ts_size(bucket_name,prefix):
    print("Input Bucket:",bucket_name)
    print("Input prefix:",prefix)
    # Initialize the S3 client
    s3 = boto3.client('s3')
    
    # List objects in the bucket
    response = s3.list_objects_v2(Bucket=bucket_name, Prefix=prefix)
    print("response:",response)
    
    dict_file_name_ts={}
    # Iterate through objects and print metadata
    for obj in response['Contents']:
        obj_key = obj['Key'].strip()
        
        if obj['Key'] != prefix+'/':
        #if obj['Key'] != prefix:
            obj_metadata = s3.head_object(Bucket=bucket_name, Key=obj_key)
            print("Object:",obj_key)
            v_ts=str(obj_metadata["LastModified"]).split("+")[0]
            print("FILE WAS LastModified:",v_ts)
            file_size=str(obj_metadata['ContentLength'])+" bytes"
            print("FILE Size:",file_size)
            dict_file_name_ts[obj_key]=v_ts+'_'+file_size
    
    return dict_file_name_ts


def sort_dates(dates_list):
    def date_key(date_string):
        return datetime.datetime.strptime(date_string, '%Y-%m-%d %H:%M:%S')
    return sorted(dates_list, key=date_key)


def get_sftp_file_last_dt(file_path, ingestion_subject):
    control_dyn = boto3.resource('dynamodb')
    table_name='lh-nonprod-ddb-gtn-execution-log'
    control_table = control_dyn.Table(table_name)

    try:
        response = control_table.scan(
            FilterExpression=Attr('src_file_path').eq(file_path) & Attr('ingestion_subject').eq(ingestion_subject),
            ProjectionExpression='src_create_date'
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("From Initial Phase of Pagination response_code:", response_code)
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

        data = response['Items']
        #print("From Initial Phase of Pagination, Number of records:", len(data))

        while 'LastEvaluatedKey' in response:
            response = control_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                          FilterExpression=Attr('src_file_name').eq(file_name) & Attr('src_file_path').eq(file_path) & Attr('ingestion_subject').eq(ingestion_subject),
                                          ProjectionExpression='src_create_date'
                                          )

            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("From Loop Phase of Pagination response_code:", response_code)
            if response_code != 200:
                raise RuntimeError("scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200")

            print("Current Phase of Pagination, Number of records:", len(response['Items']))
            data.extend(response['Items'])

    except ClientError as e:
        print('Error inside get_sftp_file_last_dt:', e)

    sftp_file_upload_dt = [e['src_create_date'] for e in data]
    print("Records:", sftp_file_upload_dt)
    print("Number of records:", len(sftp_file_upload_dt))
    return sftp_file_upload_dt


def dynamo_log_entry_init(v_config_key,v_env,v_job_id):

    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count=0
    v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
    v_error,v_error_short = "",""
    v_layer_type = "RAW"
    raw_update_items = {'id_key': v_config_key, 'glue_ingest_job_id': v_config_key, 'glue_ingest_job_run_id': 'NA','app_name': 'NA',
                        'glue_wf_name': 'NA','raw_ingestion_output_path': 'NA','incremental_fetch_expr': 'NA','current_query_being_run': 'NA'}
    ############################################################################################################################################

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
        
    try:
        #v_env=args['ENV'].lower().strip()
        #print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
        
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code=response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        
        config_records=response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
            
        config_record=config_records[0]
        app_name = config_record["app_name"]
        #secret_name = config_record["secret_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        #region_name = config_record["secret_region_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source= config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_zone = config_record["processing_zone"]
        v_base_s3_output_path = config_record["base_s3_output_path"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        #v_special_datatype_casting_dict = config_record["special_datatype_casting_dict"]
        #v_query = config_record["query"] 
        #v_csv_schema = config_record["csv_schema"]
        #v_expected_src_schema = config_record["expected_src_schema"]
        #v_incremental_fetch_expr=config_record["incremental_fetch_expr"]
        #v_datawrite_partition_dict=config_record["datawrite_partition_dict"]
        
        try: v_glue_wf_name = config_record['glue_wf_name'].format(APP=APP)
        except Exception: v_glue_wf_name="NA"
        
        
        raw_update_items['app_name']=app_name
        raw_update_items['glue_wf_name']=v_glue_wf_name
        raw_update_items['src_file_name']='NA'
        
        
        current_ts = datetime.datetime.now()
        print(current_ts)


        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,v_config_key=v_config_key))
        #logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name,v_args=args))
        
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################
        
        job_id = v_job_id #args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name,job_id=job_id))
        #job_run_id = args['JOB_RUN_ID']
        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name,job_run_id=job_run_id))
        

        raw_update_items['glue_ingest_job_id']=job_id
        raw_update_items['glue_ingest_job_run_id']=job_run_id


        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        print("current_ts_formatted=",current_ts_formatted)
        current_ts_formatted2=str(current_ts.strftime('%Y%m%d%H%M%S'))
        print("current_ts_formatted2=",current_ts_formatted2)
        logger.info("{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name, v_year=v_year,v_month=v_month, v_day=v_day))
        
        ######################################################################################################
        
        v_key_val="{}-{}-{}".format(v_data_source,v_ingestion_subject.lower(),current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))
        
        params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}
        
        metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        #print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        
      
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        
        v_output_path="NA" ##{}/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_ingestion_subject,v_year,v_month,v_day)
        #logger.info("{app_name}: S3 v_output_path: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))
        
        ######################################################################################################


        file_path= v_base_s3_output_path +'/'+ v_ingestion_subject+'/' #'/LFS Users/Danielle Dickert/GTN/Relay/Data/one_touch_invoices_dc/'
        #ingestion_subject='navlin_powerbii_extract'

        dynamo_regristered_files_list=get_sftp_file_last_dt(file_path, v_ingestion_subject.lower())
        print("dynamo_regristered_files_list=",dynamo_regristered_files_list)
        
        if len(dynamo_regristered_files_list) > 0:
            dynamo_regristered_files_list_sorted = sort_dates(dynamo_regristered_files_list)
            print("dynamo_regristered_files_list_sorted=",dynamo_regristered_files_list_sorted)
            
            v_max_src_create_date = str(dynamo_regristered_files_list_sorted[len(dynamo_regristered_files_list_sorted)-1])
            print("v_max_src_create_date=",v_max_src_create_date)
            
        
        s3_file_names_ts_dict=get_objects_name_n_filemodified_ts_size(v_base_s3_output_path.replace('s3://',''),v_ingestion_subject)
        
        files_to_regrister_freshly={}
        for file in s3_file_names_ts_dict:
            print(file,s3_file_names_ts_dict[file])
            
            if file.split('.')[-1].lower() in ['xls','xlsx','csv']:
                print("Looks like input objects is :xls/xlsx/csv")
                if len(dynamo_regristered_files_list) > 0:
                    s3_file_ts=s3_file_names_ts_dict[file].split("_")[0]
                    v_max_src_create_ts = datetime.datetime.strptime(v_max_src_create_date, '%Y-%m-%d %H:%M:%S')
                    print("v_max_src_create_ts=",v_max_src_create_ts)
                    v_s3_file_ts = datetime.datetime.strptime(s3_file_ts, '%Y-%m-%d %H:%M:%S')
                    print("v_s3_file_ts=",v_s3_file_ts)
                    
                    if v_s3_file_ts > v_max_src_create_ts:
                        print("NON-Initial Run, Also seems like some new files from last read are present in the source location")
                        files_to_regrister_freshly[file]=s3_file_names_ts_dict[file]
                else:
                    print("NO input object(s) is/are found in DynamoMetadata , hence this could be Initial Run")
                    files_to_regrister_freshly[file]=s3_file_names_ts_dict[file]
            else:
                 print("NO input object(s) is/are found in :xls/xlsx/csv")
            
        print("files_to_regrister_freshly:",files_to_regrister_freshly)


        #log_dynamodb_items = {'id_key': v_id_key,'raw_ingest_start_time': start_timestamp,'data_source': v_source,'glue_ingest_job_id': v_glue_ingest_job_id,'glue_ingest_job_run_id': v_job_id,'ingestion_subject': v_ingestion_subject,'raw_file_name': v_raw_file_name,'bucket_name': v_bucket_name, 'target_s3_path': v_target_s3_path,'src_create_date': v_utc_time,'src_file_name': sftp_file_list[1], 'src_file_path': sftp_file_list[0],'file_size': v_file_size,'table_name': v_log_table_name}
 
        
        
        if files_to_regrister_freshly == {}:
            print("Seems like NO NEW FILE TO READ")
            response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
            #print("2: ",response_code)
            logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
                
            #output_data_count=0
            v_output_path="NO_DATA_TO_WRITE"
            update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_output_path}
            response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_zone)
            logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))
                
        else:
            
            for file in files_to_regrister_freshly:
                print("FILE:",file)
                raw_update_items['src_file_name']=file
                print("FILE MOD TS & SIZE:",files_to_regrister_freshly[file])
                response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
                #print("2: ",response_code)
                logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
                print("process_log_insertion complete")
                
                v_src_create_date=files_to_regrister_freshly[file].split("_")[0]
                print("v_src_create_date=",v_src_create_date)
                v_src_filesize=files_to_regrister_freshly[file].split("_")[1]
                print("v_src_filesize=",v_src_filesize)
                
                v_output_path=file_path
                
                update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_output_path,'src_file_path':file_path,'src_create_date':v_src_create_date,'src_Filesize':v_src_filesize}
                print("update_info_dict:",update_info_dict)
                print("v_zone=",v_zone)
                
                response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_zone)
                logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))
            ##logger.info("{app_name}: S3 write records count= {output_data_count}".format(app_name=app_name,output_data_count=output_data_count))
    
    except Exception as e:
        v_error=str(e)
        #v_output_path=""
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))
        #print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
        #raise e 
            
    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if len(v_error) > 500:
        output_data_count=0
        try:
            v_error_short= v_error.split("Caused by:")[1].split("at ")[0]
        except Exception as e1:
            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
            try:
                v_error_short= v_error.split("Trace:")[1].split("Exception:")[1]
            except Exception as e2:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
                v_error_short=v_error[:500]
    else:
        v_error_short=v_error
        
    
    #v_raw_folder_name=v_output_path
    ##update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
    #update_info_dict['raw_ingest_errors']=v_error_short
   
    
    if v_error != "":
        utility_modules.message_content(raw_update_items, v_error, v_layer_type,v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
    #job.commit()