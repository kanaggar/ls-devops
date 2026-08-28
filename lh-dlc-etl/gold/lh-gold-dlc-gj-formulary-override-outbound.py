import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.styles import Protection
from openpyxl import Workbook
from openpyxl import load_workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import quote_sheetname
from openpyxl.styles import Color, Fill
from openpyxl.cell import Cell
from openpyxl.styles import Font,PatternFill
import pandas as pd
from tempfile import NamedTemporaryFile

args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','SSM_PARAMETER_NAME','config_key'])

v_config_key = args['config_key']

## Logger Stuff ##
logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.info("TESTING check..!!")

#define S3 resource
s3_resource = boto3.resource('s3')

#define S3 client
s3_client = boto3.client('s3')

def get_running_job_id(job_name):
    session = boto3.session.Session()
    glue_client = session.client('glue')
    try:
        response = glue_client.get_job_runs(JobName=job_name)
        for res in response['JobRuns']:
            print("Job Run id is:"+res.get("Id"))
            print("status is:"+res.get("JobRunState"))
            if res.get("JobRunState") == "RUNNING":
                return res.get("Id")
        else:
            return None
    except ClientError as e:
        raise Exception("boto3 client error in get_status_of_job_all_runs: {}".format(e))
    except Exception as e:
        raise Exception("Unexpected error in get_status_of_job_all_runs: {}".format(e))
        

def connect_to_redshift(dbname, host, user, port=5439, **kwargs):
    global connect, cursor
    connect = psycopg2.connect(dbname=dbname,
                               host=host,
                               port=port,
                               user=user,
                               **kwargs)

    cursor = connect.cursor()

def redshift_to_pandas(sql_query):
    # pass a sql query and return a pandas dataframe
    cursor.execute(sql_query)
    columns_list = [desc[0] for desc in cursor.description]
    data = pd.DataFrame(cursor.fetchall(), columns=columns_list)
    return data
    
def format_excel(temporary_filename, file_name):
    column_headers=('A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y')

    wb = load_workbook(temporary_filename) 
    sheet_names = list(wb.sheetnames)

    for sheet in sheet_names:
        worksheet = wb[sheet]
        for i,col in enumerate(worksheet.columns):
            max_length = 0
            column = column_headers[i] # Get the column name
            for cell in col:
                try: # Necessary to avoid error on empty cells
                    if len(str(cell.value)) > max_length and len(str(cell.value))!=100:
                        max_length = len(cell.value)                       
                except:
                    pass
            adjusted_width = (max_length + 2) * 1.2
            worksheet.column_dimensions[column].width = adjusted_width
    #Save File to temporary file
    with NamedTemporaryFile() as tmp:
        temporary_filename = '/tmp/{}'.format(file_name)
        wb.save(temporary_filename)
        
def create_override_file(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count=0
    v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
    v_error = ""
    v_layer_type = "REDSHIFT_PROC_CALL"
    print("v_config_key :", v_config_key)
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': v_config_key, 'glue_redshift_job_run_id': 'NA','app_name': 'NA',
                        'glue_wf_name': 'NA', 'procedure_to_call': 'NA', 'target_table_name': 'NA'}

    ############################################################################################################################################
    
    try:
    
        v_env=args['ENV'].lower().strip()
        print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV = utility_modules.get_aws_paramteres(v_env)
        
        ######################################################################################################
        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted2=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        ######################################################################################################
                
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code=response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        
        config_records=response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
        
        
        config_record=config_records[0]
        app_name = config_record["app_name"]
        override_output_table = config_record["override_output_table"]
        pullthrough_tableau_table = config_record["pullthrough_tableau_table"]
        file_name = config_record["file_name"]
        s3_bucket_name = config_record["s3_bucket_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        target_s3_path = config_record["target_s3_path"]
        sftp_target_location = config_record["sftp_target_location"]
        
        try: v_glue_wf_name = config_record['glue_wf_name']
        except Exception: v_glue_wf_name="NA"
        
        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        
        job_run_id=get_running_job_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
        
        
        redshift_update_items['glue_redshift_job_id']= job_id
        redshift_update_items['glue_redshift_job_run_id']= job_run_id
        redshift_update_items['app_name']= app_name
        redshift_update_items['glue_wf_name']= v_glue_wf_name
        
        
        secret_name = config_record["secret_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        region_name = config_record["secret_region_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_ingestion_subject = config_record["ingestion_subject"]

        v_zone=config_record["processing_zone"] 
        
        logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))
        
        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))

        username, password = utility_modules.get_secret(secret_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
        
        logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
        v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
        host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
        logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
        ######################################################################################################
        
        v_key_val="{}-{}-{}".format(v_data_source,v_ingestion_subject.lower(),current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))
        
        params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}    
        metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        #print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        
        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        #print("2: ",response_code)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
       
        
        # MAIN FUNCTIONALITY HERE
        
        global len_col
        len_col=[]

        #Setup Redshift Connection
        connect_to_redshift(dbname, host, username, port, password=password)					

        #Get results of "stg_payer_form_override_output" table and writes to excel in Sheet1
        override_output_query='select *  from '+override_output_table
        df_override_output=redshift_to_pandas(override_output_query)
        wb = Workbook()
        ws = wb.active
        ws.title = "lifescan_mmit_formulary_overrid"
        for r in dataframe_to_rows(df_override_output,index=False,header=True):
            ws.append(r)
        for cell in ws["1:1"]:
            cell.font = Font(bold=True)  
            cell.fill=PatternFill(fgColor="add8e6", fill_type = "solid")
        
        #Save File to temporary file
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(file_name)
            wb.save(temporary_filename)
        logger.info("{app_name}: Process to write output of stg_payer_form_override_output table to Sheet-lifescan_mmit_formulary_overrid is Completed".format(app_name=app_name))


        # Get the list of Allowed Domain Values for each of the override fields and write to excel in Sheet2
        field_names=['ls_formulary_design_desc','ls_preferred','ls_preferred_desc','ls_formulary_design',
        'national_org_name','regional_org_name','benefit_admin_name']
        wb = load_workbook(temporary_filename) 
        ws = wb.create_sheet('domain values')
        
        for i in range(len(field_names)):
            domain_values_query = 'select distinct '+field_names[i]+' as col from '+pullthrough_tableau_table+' where '+field_names[i]+' IS NOT NULL'
            df_domain_values = redshift_to_pandas(domain_values_query)
            col_list = df_domain_values['col'].values.tolist()         
            len_col.append(len(col_list))
            for j in range(len(col_list)):
                ws.cell(row=1,column=i+1).value=field_names[i]
                ws.cell(row=1, column=i+1).font =Font(bold=True)
                ws.cell(row=1, column=i+1).fill=PatternFill(fgColor="add8e6", fill_type = "solid")
                ws.cell(row=j+2,column=i+1).value=col_list[j]

        #Save File to temporary file
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(file_name)
            wb.save(temporary_filename)
        logger.info("{app_name}: Process to write list of values to Sheet-Domain Values is Completed".format(app_name=app_name))
        

        #Format the excel
        format_excel(temporary_filename, file_name)
        
        logger.info("{app_name}: Formatting the excel-lifescan_mmit_formulary_overrid is completed".format(app_name=app_name))
        
        #Create Datavalidations for the override fields in the excel sheet1
        wb = load_workbook(temporary_filename) 
        ws1=wb['lifescan_mmit_formulary_overrid']
        ws2=wb['domain values']
        f_ls_formulary_design_desc='{0}!$A$2:$A$'+str(len_col[0]+1)
        f_ls_preferred='{0}!$B$2:$B$'+str(len_col[1]+1)
        f_ls_preferred_desc='{0}!$C$2:$C$'+str(len_col[2]+1)
        f_ls_formulary_design='{0}!$D$2:$D$'+str(len_col[3]+1)
        f_national_org_name='{0}!$E$2:$E$'+str(len_col[4]+1)
        f_regional_org_name='{0}!$F$2:$F$'+str(len_col[5]+1)
        f_benefit_admin_name='{0}!$G$2:$G$'+str(len_col[6]+1)
        dv = DataValidation(type="list", formula1=f_ls_formulary_design_desc.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('P2:P1048576')
        ws1.add_data_validation(dv)
        dv = DataValidation(type="list", formula1=f_ls_preferred.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('T2:T1048576')
        ws1.add_data_validation(dv)
        dv = DataValidation(type="list", formula1=f_ls_preferred_desc.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('V2:V1048576')
        ws1.add_data_validation(dv)
        dv = DataValidation(type="list", formula1=f_ls_formulary_design.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('X2:X1048576')
        ws1.add_data_validation(dv)
        dv = DataValidation(type="list", formula1=f_national_org_name.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('B2:B1048576')
        ws1.add_data_validation(dv)
        dv = DataValidation(type="list", formula1=f_regional_org_name.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('D2:D1048576')
        ws1.add_data_validation(dv)
        dv = DataValidation(type="list", formula1=f_benefit_admin_name.format(quote_sheetname('domain values')),allow_blank=True)
        dv.add('F2:F1048576')
        ws1.add_data_validation(dv)
        ws1.freeze_panes = 'A2'
        ws2.sheet_state = 'hidden'
        
        logger.info("{app_name}: Datavalidations to the excel-lifescan_mmit_formulary_overrid is completed".format(app_name=app_name))
        
        #Locking Non-override columns and unlocking override columns so the use can only edit override columns
        ws1.protection.sheet = True
        for cell in ws1['P']:
            cell.protection = Protection(locked=False)
        for cell  in ws1['T']:
            cell.protection = Protection(locked=False)
        for cell  in ws1['V']:    
            cell.protection = Protection(locked=False)
        for cell  in ws1['X']: 
            cell.protection = Protection(locked=False)
        for cell  in ws1['B']:
            cell.protection = Protection(locked=False)
        for cell  in ws1['D']:
            cell.protection = Protection(locked=False)
        for cell  in ws1['F']:
            cell.protection = Protection(locked=False)
            
        logger.info("{app_name}: Locking the Non-Override columns in  excel-lifescan_mmit_formulary_overrid is completed".format(app_name=app_name))
        
        #Save File to temporary file
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(file_name)
            wb.save(temporary_filename)
        
        logger.info("{app_name}: MMIT_FORMULARY_QUARTERLY_OVERRIDES Excel has been generated".format(app_name=app_name))
        
        
        #Upload file to S3
        s3_resource.Bucket(s3_bucket_name).upload_file(Filename=temporary_filename, Key=target_s3_path+'/'+file_name)
        
        logger.info("{app_name}: MMIT_FORMULARY_QUARTERLY_OVERRIDES Excel has been generated".format(app_name=app_name))
        
        #Initialize FTP client
        ftp_client = utility_modules.get_ftp_server_conn(v_env)
        logger.info("{app_name}: Initialize FTP client completed - {ftp_client}".format(app_name=app_name,ftp_client=ftp_client))
        
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(file_name)
            s3_client.download_file(s3_bucket_name, target_s3_path+'/'+file_name, temporary_filename)
        logger.info("{app_name}: File downloaded to temporary location".format(app_name=app_name))
        
        with open(temporary_filename, 'rb') as f:
            ftp_client.storbinary(f'STOR {sftp_target_location}/{file_name}', f)
        logger.info("{app_name}: File uploaded to Citrix location".format(app_name=app_name))
   
    # MAIN FUNCTIONALITY ENDS HERE
    
    except Exception as e:
        v_error=str(e)
        v_output_path=""
        output_data_count=0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))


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
        
    
    v_raw_folder_name=file_name
    update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
    response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        #utility_modules.message_content(redshift_update_items, v_error, v_layer_type,v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
    
#Call the main function
create_override_file(v_config_key)