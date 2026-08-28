import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
import openpyxl
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.styles import Protection
from openpyxl import Workbook
from openpyxl import load_workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import quote_sheetname
from openpyxl.styles import Color, Fill
from openpyxl.cell import Cell
from openpyxl.styles import Font,PatternFill,Border, Side, Alignment, Protection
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
    
def get_today_date():
    #Get today's date
    today = datetime.date.today()
    #Extract current month from today's date
    current_month  = format(today, '%B')
    #Convert today's datetime object into string format
    timestampStr = today.strftime("%m-%d-%Y")
    #Get month-date-year from converted datetime string object
    #todays_date_list = timestampStr.split('-')
    
    return timestampStr
 
def create_otr_dashboard_report(v_config_key):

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
        print("app_name",app_name)
        wrk_otr_dashboard_table = config_record["wrk_otr_dashboard_table"]
        otr_download_data_table = config_record["otr_download_data_table"]
        otr_devices_data_table = config_record["otr_devices_data_table"]
        otr_behavior_data_table = config_record["otr_behavior_data_table"]
        otr_hcp_patients_data_table = config_record["otr_hcp_patients_data_table"]
        
        #file_name = config_record["file_name"].format(CURRENT_TIMESTAMP=current_ts_formatted2)
        timestampStr = get_today_date()
        file_n = config_record["file_name"].format(CURRENT_TIMESTAMP=current_ts_formatted2)
        file_name = file_n+ timestampStr.split('-')[1] + '_' + timestampStr.split('-')[0] +'_'+ timestampStr.split('-')[2]+'.xlsx' 
        
        s3_bucket_name = config_record["s3_bucket_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        target_s3_path = config_record["target_s3_path"]
        sftp_target_location = config_record["sftp_target_location"]
        print("sftp_target_location",sftp_target_location)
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
        
        logger.info("{app_name}: Main Functionality has Started".format(app_name=app_name))
        
        #Setup Redshift Connection
        connect_to_redshift(dbname, host, username, port, password=password)	
        print("1")

        column_headers=('A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z')
        
        source=['Days in period','iTunes Connect','Google Play Dev Console','calculated','calculated','iTunes Connect','Google Play Dev Console','App Annie','Google Play Dev Console','DW','calculated','DW','DW','DW','DW','Google Analytics','Google Analytics','Google Analytics','Google Analytics','Google Analytics','DW','DW','DW','Google Analytics','Google Analytics','Google Analytics','Google Analytics','Google Analytics','Google Analytics','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','Calculated','DW','Calculated','DW','DW','Calculated','Excel from Karen Foote','Excel from Karen Foote','Excel from Karen Foote','Excel from Karen Foote','GA','Prod DB','Prod DB','DW']
        df_source=pd.DataFrame(source)
        print("2")
        output_report_name=file_name

        #Get results of "stg_payer_form_override_output" table and writes to excel in Sheet1
        otr_dashboard_table_query='SELECT * FROM '+wrk_otr_dashboard_table
        df_otr_dashboard_table=redshift_to_pandas(otr_dashboard_table_query)
        rows, columns = df_otr_dashboard_table.shape
        header = ['month_start','Days in period','New DL – iOS 30d','New DL – Andr. 30d','iOS : Android','New DL per day','Cumulative App Store Downloads iOS (Lifetime Downloads)','Cumulative App Store Downloads Android (Lifetime Downloads)','Rating iOS','Rating Android','% new users connected BLE BGM','% US vs ROW app downloads','Active 7d','Active 14d','Active 30d','% of mobile users who also use web 30d','Screens / Session','%iOS Sessions','% Android Sessions','% Sessions US ','% Sessions ROW','Active 7d','Active 14d','Active 30d','Pages/Session','% Session windows desktop','% Session MAC desktop','% Sessions other mobile browsers','% Sessions US ','% Sessions ROW','Vibe/Ping','Verio (IQ,Sync,flex)','OneTouch<sup>&#0174;</sup> Verio Reflect','OneTouch<sup>&#0174;</sup> Ultra Plus Reflect','Select Plus','Legacy','Avg Patients Avg BG','% Patients Hypos (<=70)','% Patients Hypers(>=180)','% Patients Clinical Severe Low(<40)','% Patients Clinical Severe High (>350)','% Patients with Manual reading last 90 days','Total count of BG Readings Log IDs in  the system','Total count of Manual BG Reading logs in the system','Count of Data Transfer Logs iOS in the month','Count of Data Transfer Logs Android in the month','Count of total Food Log IDs in the system w Carbs (is not null)','Total Clinics (till date)','Total HCPS (till date)','HCP Accts created 30d','2net transfers (30d) ','Active HCPs 7d','Active HCPs 14d','Active HCPs 30d','Active HCP Sessions 7d','Active HCP Sessions 14d','Active HCP Sessions 30d','*Avg. Test Freq.','<1','1 to 2','2 to 3','3 to 4','4 to 5','>5','Total Patients till date in the system','Percentage Increase of accounts created than previous month','Patients associated with a device tillDate','% of patients associated with a device TillDate','Patients created in the month','Patients associated with device during the month','% of patients associated with a device during the month','Customer Care Call Volume Mobile','Customer Care Call Volume Consumer Web','Customer Care Call Volume HCP Web','Customer Care Call Volume API','Apple Health User Enable Unique Event Count','Kaiser','Walgreens','Number of Patient accounts connected to Clinics in the month']
        header_index = [str(i).zfill(3) for i in list(range(columns))]
        new_header = [i + '. ' + j for i, j in zip(header_index, header)] 
        df_otr_dashboard_table.columns = new_header

        #Normalize all the metric columns
        df_otr_dashboard_table2=df_otr_dashboard_table.melt(id_vars=["000. month_start"],var_name="Dashboard Metric",value_name="Metric Value")

        #Pivot Month Start column from rows to columns
        df_otr_dashboard_table3=df_otr_dashboard_table2.pivot_table('Metric Value', ['Dashboard Metric'], '000. month_start')

        #Remove the appended number to the Dashboard Metric column
        df_otr_dashboard_table3_index = df_otr_dashboard_table3.index.tolist()
        new_df_otr_dashboard_table3_index = [s[4:] for s in df_otr_dashboard_table3_index]
        df_otr_dashboard_table3.index = new_df_otr_dashboard_table3_index
        ### adding from chatgpt
        source = source[:len(df_otr_dashboard_table3)]
        #Add Source column in the middle
        df_otr_dashboard_table3.insert (0,"Source", source)
        logger.info("{app_name}: Otr_dashboard Dataframe Complete".format(app_name=app_name))

        #Read the country downloads excel file generated by Talend job
        country_downloads_query = '''select month_start,country,locale_id,ios_downloads,android_downloads,total_downloads,ios_vs_android,new_downloads_per_day from
        (select month_start,country,locale_id,ios_downloads,android_downloads,ios_downloads+android_downloads as total_downloads, 
        cast(ios_downloads as float8)/(case when cast(total_downloads as float8)=0 then 1 else cast(total_downloads as float8) end) *100  as ios_vs_android,
        round(total_downloads/datediff(day,month_start,add_months(month_start,1))) as new_downloads_per_day
        from '''+otr_download_data_table+''' UNION ALL 
        select month_start,'Total Downloads' as country,null as locale_id,sum(ios_downloads),sum(android_downloads),sum(ios_downloads+android_downloads) as total_downloads,null as ios_vs_android,
        null as new_downloads_per_day from '''+otr_download_data_table+''' group by month_start
        UNION ALL 
        select month_start,'US % of world' as country,null as locale_id,
        round(cast(sum(case when country='United States' then ios_downloads else 0 end) as float8)/cast(sum(case when country<>'United States' then ios_downloads else 0 end) as float8)*100),
        round(cast(sum(case when country='United States' then android_downloads else 0 end) as float8)/cast(sum(case when country<>'United States' then android_downloads else 0 end) as float8)*100),
        round(cast(sum(case when country='United States' then ios_downloads+android_downloads else 0 end) as float8)/cast(sum(ios_downloads+android_downloads) as float8)*100),
        null as ios_vs_android,
        null as new_downloads_per_day from '''+otr_download_data_table+''' group by month_start
        )
        order by month_start,coalesce(locale_id,10000),country'''
        df_country_downloads=redshift_to_pandas(country_downloads_query)
        rows, columns = df_country_downloads.shape
        header = ['Month Start','Country','Country ID','iOS Downloads','Android Downloads','Total Downloads','iOS vs Android','New Downloads Per Day']
        df_country_downloads.columns = header
        logger.info("{app_name}: Downloads Dataframe Complete".format(app_name=app_name))

        #Read the devices excel file generated by Talend job
        devices_query = '''select month_start,device_name,device_lookup_id,patient_id,percent_total_Devices*100,transmission_sets_id from
        (select month_start,device_name,device_lookup_id,patient_id,percent_total_Devices,transmission_sets_id 
        from '''+otr_devices_data_table+''' UNION ALL
        select month_start,'Summary',null as device_lookup_id,sum(patient_id),sum(percent_total_Devices),sum(transmission_sets_id)
        from '''+otr_devices_data_table+''' group by month_start) 
        order by month_start,coalesce(device_lookup_id,10000)'''
        df_devices=redshift_to_pandas(devices_query)
        rows, columns = df_devices.shape
        header = ['Month Start','Device Name','Device Lookup ID','Patient ID','% Total Devices','Transmission Sets ID']
        df_devices.columns = header
        
        logger.info("{app_name}: Devices Dataframe Complete".format(app_name=app_name))

        #Read the behavior excel file generated by Talend job
        behavior_query='''select month_start,country,locale_id,mode,total_users,last_30_Days_users,last_14_Days_users,last_7_Days_users from
        (select month_start,country,locale_id,mode,total_users,last_30_Days_users,last_14_Days_users,last_7_Days_users from '''+otr_behavior_data_table+''' UNION
         select month_start,'' as country,null as locale_id,'TOTAL'||' '||mode as mode,sum(total_users),sum(last_30_Days_users),sum(last_14_Days_users),sum(last_7_Days_users)
         from '''+otr_behavior_data_table+''' group by month_start,mode)
         where mode in ('MOBILE','TOTAL MOBILE','WEB','TOTAL WEB','WEB+MOBILE','TOTAL WEB+MOBILE','NO TRANSFERS','TOTAL NO TRANSFERS')
         order by month_start,
         case when mode in ('MOBILE','TOTAL MOBILE') then 1 
              when mode in ('WEB','TOTAL WEB') then 2 
              when mode in ('WEB+MOBILE','TOTAL WEB+MOBILE') then 3 
              when mode in ('NO TRANSFERS','TOTAL NO TRANSFERS') then 4 end,
         coalesce(locale_id,10000)'''
        df_behavior = redshift_to_pandas(behavior_query)
        rows, columns = df_behavior.shape
        header = ['Month Start','COUNTRY','LOCALE','MODE','TOTAL_USERS','LAST 30 DAYS_USERS','LAST 14 DAYS_USERS','LAST 7 DAYS_USERS']
        df_behavior.columns = header
        
        logger.info("{app_name}: Behavior Dataframe Complete".format(app_name=app_name))

        #Read the behavior excel file generated by Talend job
        users_hcps_query=''' select month_start,country,locale_id,total_users,total_hcps from
        (select month_start,country,locale_id,total_users,total_hcps from '''+otr_hcp_patients_data_table+''' UNION ALL
        select month_start,'Total' as country,null as locale_id,sum(total_users),sum(total_hcps) from '''+otr_hcp_patients_data_table+''' group by month_start)
        order by month_start,coalesce(locale_id,10000)'''
        df_users_hcps = redshift_to_pandas(users_hcps_query)
        rows, columns = df_users_hcps.shape
        header = ['Month Start','COUNTRY','LOCALE_ID','TOTAL_USERS','TOTAL_HCPs']
        df_users_hcps.columns = header
        
        logger.info("{app_name}: Users HCPs Dataframe Complete".format(app_name=app_name))

        #Write to excel file
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(output_report_name)

            writer = pd.ExcelWriter(temporary_filename)
            df_otr_dashboard_table3.to_excel(writer,'Dashboard')
            df_country_downloads.to_excel(writer,'Country Downloads',index=False)
            df_devices.to_excel(writer,'Devices',index=False)
            df_behavior.to_excel(writer,'Behavior',index=False)
            df_users_hcps.to_excel(writer,'Total Users & HCPs by Country',index=False)
            writer.save()
            
        logger.info("{app_name}: First Phase of Excel Complete".format(app_name=app_name))

        #Open in pyxl
        wb = openpyxl.load_workbook(filename = temporary_filename)
        ws = wb["Dashboard"]

        #Change font to Non Bold for first column
        for i in range(2,150):
            ws['A'+str(i)].font = Font(bold=False)

        #Add descriptive rows
        ws.insert_rows(3)
        ws['A3'] = "Mobile - Acquisition"
        ws['A3'].font = Font(bold=True)

        ws.insert_rows(14)
        ws.insert_rows(15)
        ws['A15'] = "Mobile - Behavior"
        ws['A15'].font = Font(bold=True)

        ws.insert_rows(25)
        ws.insert_rows(26)
        ws['A26'] = "Web - Behavior & Acquisition"
        ws['A26'].font = Font(bold=True)

        ws.insert_rows(36)
        ws.insert_rows(37)
        ws['A37'] = "% of Device Usage"
        ws['A37'].font = Font(bold=True)

        ws.insert_rows(44)
        ws.insert_rows(45)
        ws['A45'] = "Clinical Outcomes"
        ws['A45'].font = Font(bold=True)

        ws.insert_rows(57)
        ws.insert_rows(58)
        ws['A58'] = "HCP Activities and Clinics"
        ws['A58'].font = Font(bold=True)

        ws.insert_rows(69)
        ws.insert_rows(70)
        ws.insert_rows(71)
        ws['A71'] = "Business Outcomes"
        ws['A71'].font = Font(bold=True)

        ws.insert_rows(73)
        ws['A73'] = "*Count of Patients -  Average testing range"
        ws['A73'].font = Font(bold=True)

        ws.insert_rows(80)
        ws.insert_rows(81)
        ws['A81'] = "Total Accounts"
        ws['A81'].font = Font(bold=True)

        ws.insert_rows(93)
        ws.insert_rows(94)
        ws['A94'] = "Connections"
        ws['A94'].font = Font(bold=True)

        '''for col in column_headers[2:]:
            ws[col+'12'].value=ws[col+'12'].value/100
            ws[col+'12'].number_format='0.00%'
            ws[col+'13'].value=ws[col+'13'].value/100
            ws[col+'13'].number_format='0.00%'''

        #Apply thin border
        for i in range(2,150):
            ws['A'+str(i)].border = Border(left=Side(style=None),right=Side(style=None),top=Side(style=None),bottom=Side(style=None))

        for i,col in enumerate(ws.columns):
            max_length = 0
            column = column_headers[i] # Get the column name
            for cell in col:
                try: # Necessary to avoid error on empty cells
                    if len(str(cell.value)) > max_length and len(str(cell.value))!=100:
                        max_length = len(cell.value)                       
                except:
                    pass
                adjusted_width = (max_length + 2) * 1.2
                ws.column_dimensions[column].width = adjusted_width
        
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(output_report_name)
            wb.save(filename = temporary_filename)
          ###################here
        print("app_name",app_name)
        logger.info("{app_name}: MMIT_FORMULARY_QUARTERLY_OVERRIDES Excel has been generated".format(app_name=app_name))
        
   
        
        #Upload file to S3
        s3_resource.Bucket(s3_bucket_name).upload_file(Filename=temporary_filename, Key=target_s3_path+'/'+file_name)
        print('bucket_name',s3_bucket_name+target_s3_path+'/'+file_name)
        logger.info("{app_name}: MMIT_FORMULARY_QUARTERLY_OVERRIDES Excel has been generated".format(app_name=app_name))
        
        #Initialize FTP client
        ftp_client = utility_modules.get_ftp_server_conn(v_env)
        logger.info("{app_name}: Initialize FTP client completed - {ftp_client}".format(app_name=app_name,ftp_client=ftp_client))
        
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(file_name)
            s3_client.download_file(s3_bucket_name, target_s3_path+'/'+file_name, temporary_filename)
        logger.info("{app_name}: File downloaded to temporary location".format(app_name=app_name))
        
        sftp_target_location = config_record["sftp_target_location"]
        print("sftp_target_location",sftp_target_location)
        with open(temporary_filename, 'rb') as f:
            ftp_client.storbinary(f'STOR {sftp_target_location}/{file_name}', f)
        print("sftp_target_location",sftp_target_location)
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
        print("app_name",app_name)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
    
