import sys
import psycopg2
from awsglue.utils import getResolvedOptions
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
from openpyxl.styles import Color, Fill,Font
from openpyxl.styles import colors
from openpyxl.cell import Cell
from openpyxl.styles import Font,PatternFill,Border, Side, Alignment, Protection
import pandas as pd
from tempfile import NamedTemporaryFile
import numpy as np
import datetime as dt
import shutil
import xlsxwriter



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
    today = dt.date.today()
    #Extract current month from today's date
    current_month  = format(today, '%B')
    #Convert today's datetime object into string format
    timestampStr = today.strftime("%m-%d-%Y")
    #Get month-date-year from converted datetime string object
    #todays_date_list = timestampStr.split('-')
    
    return timestampStr

def get_cm_address(clinic_reports):
    cm_address = clinic_reports + 'CM_address.csv'
    #Give column names to cm_hcp_address_NA dataframe
    df_cm_address = pd.read_csv(cm_address, header = None, names = ['GLOBAL_USERS_ID','HCP_NAME', 'Email_Address', 'Clinic_Code','CLINIC_NAME','Address','ZIPCODE','COUNTRY_TEXT'
    ])
    
    return df_cm_address    

 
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
        current_ts = dt.datetime.now()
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
        '''dim_users_vw_table = config_record["dim_users_vw_table"]#dwh.dim_users_vw
        DIM_HCP_vw_table = config_record["DIM_HCP_vw_table"]#dwh.DIM_HCP_vw
        dim_clinics_vw_table = config_record["dim_clinics_vw_table"]#dwh.dim_clinics_vw
        dim_COUNTRY_vw _table = config_record["dim_COUNTRY_vw _table"]#dwh.dim_COUNTRY_vw 
        FACT_Session_vw _table = config_record["FACT_Session_vw _table"]#dwh.FACT_Session_vw 
        DIM_Users_vw_table = config_record["DIM_Users_vw_table"]#dwh.DIM_Users_vw
        FACT_Patient_clinics_vw_table = config_record["FACT_Patient_clinics_vw_table"]#dwh.FACT_Patient_clinics_vw
        FACT_BG_Readings_log_vw_table = config_record["FACT_BG_Readings_log_vw_table"]#dwh.FACT_BG_Readings_log_vw
        fact_data_xfer_log_vw_table = config_record["fact_data_xfer_log_vw_table"]#dwh.fact_data_xfer_log_vw
        stg_calendar_table = config_record["stg_calendar_table"]#dwh.stg_calendar
        fact_TRANSMISSION_SETS_vw_table = config_record["fact_TRANSMISSION_SETS_vw_table"]#dwh.fact_TRANSMISSION_SETS_vw
        dim_DEVICE_TYPES_LOOKUP_vw_table = config_record["dim_DEVICE_TYPES_LOOKUP_vw_table"]#dwh.dim_DEVICE_TYPES_LOOKUP_vw
        '''
        timestampStr = get_today_date()
        file_n = config_record["file_name"].format(CURRENT_TIMESTAMP=current_ts_formatted2)
        file_name = file_n+ timestampStr.split('-')[0] + '.' + timestampStr.split('-')[1] +'.'+ timestampStr.split('-')[2]+'.xlsx' 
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

        column_headers=('A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z')

        source=['Days in period','iTunes Connect','Google Play Dev Console','calculated','calculated','iTunes Connect','Google Play Dev Console','App Annie','Google Play Dev Console','DW','calculated','DW','DW','DW','DW','Google Analytics','Google Analytics','Google Analytics','Google Analytics','Google Analytics','DW','DW','DW','Google Analytics','Google Analytics','Google Analytics','Google Analytics','Google Analytics','Google Analytics','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','DW','Calculated','DW','Calculated','DW','DW','Calculated','Excel from Karen Foote','Excel from Karen Foote','Excel from Karen Foote','Excel from Karen Foote','GA','Prod DB','Prod DB','DW']
        df_source=pd.DataFrame(source)

        output_report_name=file_name
###############################################################get_cm_address################################################
        #Read the CM_address.csv excel file generated by Talend job
        CM_address_query ='''SELECT distinct U.GLOBAL_USERS_ID, U.FIRST_NAME|| ' ' ||U.LAST_NAME as HCP_NAME, U.EMAIL_ADDRESS, clinic_code/*h_cid AS CLINICS_ID*/, c_name as CLINIC_NAME,  
        coalesce(U.address1,'')||' '||coalesce(U.address2,'')||' '||coalesce(U.address3,'')||' '||coalesce(U.CITY_LOCALE,'')||' '||coalesce(U.STATE_Prov ,'') AS Address,  U.Zip_Postal AS ZIPCODE, CO.COUNTRY_TEXT
        FROM  dwh.dim_users_vw u
        INNER JOIN 
            (SELECT
                 global_users_id ,
                 MAX(user_last_updated_dt) AS MaxDateTime
            FROM dwh.dim_users_vw
            GROUP BY global_users_id) groupedtt
            ON u.global_users_id = groupedtt.global_users_id
            /*      Changed by Amey on 2021/04/28
                    Changing the join condition to coalesce to dummy value to avoid join break */
                AND coalesce(u.user_last_updated_dt,'12341234') = coalesce(groupedtt.MaxDateTime,'12341234')
        LEFT JOIN (select h.global_users_id as h_id, h.clinics_id as h_cid,clic.clinic_code from dwh.DIM_HCP_vw h inner join dwh.dim_clinics_vw clic on h.clinics_id=clic.clinics_id
        inner join
            (SELECT
                 global_users_id ,
                 MAX(updated_dt_key) AS MaxDateTime
            FROM dwh.DIM_HCP_vw
            where IS_DELETED = False
            GROUP BY global_users_id) groupedtt1
            ON h.global_users_id = groupedtt1.global_users_id
                /*      Changed by Amey on 2021/04/28
                    Changing the join condition to coalesce to dummy value to avoid join break */
                AND coalesce(h.updated_dt_key,'12341234') = coalesce(groupedtt1.MaxDateTime,'12341234')) 
            ON U.GLOBAL_USERS_ID = h_id
         join
        (SELECT c.clinics_id as c_id, c.name as c_name 
        FROM  dwh.dim_clinics_vw c
        INNER JOIN 
            (SELECT
                 clinics_id ,
                 MAX(updated_dt_key) AS MaxDateTime
            FROM dwh.dim_clinics_vw
            GROUP BY clinics_id) groupedtt2
            ON c.clinics_id = groupedtt2.clinics_id
                /*      Changed by Amey on 2021/04/28
                    Changing the join condition to coalesce to dummy value to avoid join break */
                AND coalesce(c.updated_dt_key,'12341234') = coalesce(groupedtt2.MaxDateTime,'12341234'))
            ON c_id = h_cid 
        JOIN dwh.dim_COUNTRY_vw CO
            ON CO.COUNTRIES_ID = U.LOCALE_ID
                AND CO.ACTIVE = 1
        where U.SUB_ROLES_ID IN ('SUBROLE2','SUBROLE3') and u.locale_id in (1,3,2,4,5,9,10,11,12,13,6,17,18,19,20,21,22,23,24,25,26,27,29,30,32,33,34,35,36)
         /* Locale_id 26 added as a part of tokyo data ingestion by Aditya */
        AND NOT(UPPER(U.FIRST_NAME || ' ' || U.LAST_NAME) SIMILAR TO '%(_OQ|OQ_|_oq|oq_|_DMY|DMY_|_dmy|dmy_|OQ|DUMMY|Dummy|dummy|TEST|test|Test|dmy|DCF-CUSTSRVC-CA|DCF-CUSTSRVC-UK|DCF-CUSTSRVC-US|DCF-CUSTSRVC-FR|DCF-TIER3-MX|DCF-TIER3-QA|DCF-TIER3-DZ|DCF-TIER3-CO|DCF-TIER3-BR|DCF-TIER3-UAE|DCF-TIER3-CL|DCF-TIER3-AR|DCF-TIER3-IN|DCF-TIER3-US)%')
        AND NOT(UPPER(c_name) SIMILAR TO '%(_OQ|OQ_|_oq|oq_|_DMY|DMY_|_dmy|dmy_|OQ|DUMMY|Dummy|dummy|TEST|test|Test|dmy|DCF-CUSTSRVC-CA|DCF-CUSTSRVC-UK|DCF-CUSTSRVC-US|DCF-CUSTSRVC-FR|DCF-TIER3-MX|DCF-TIER3-QA|DCF-TIER3-DZ|DCF-TIER3-CO|DCF-TIER3-BR|DCF-TIER3-UAE|DCF-TIER3-CL|DCF-TIER3-AR|DCF-TIER3-IN|DCF-TIER3-US)%')
        '''
        df_cm_address = redshift_to_pandas(CM_address_query)
        header = ['GLOBAL_USERS_ID','HCP_NAME', 'Email_Address', 'Clinic_Code','CLINIC_NAME','Address','ZIPCODE','COUNTRY_TEXT']
        rows, columns = df_cm_address.shape
        df_cm_address.columns = header
        print(df_cm_address.shape)
        logger.info("{app_name}: CM_Address Dataframe Complete".format(app_name=app_name))
############################################################get_hcp_sessions_all_countries#################################
        #Read the hcp_sessions_allcountries.csv excel file generated by Talend job
        hcp_sessions_allcountries_query = ''' SELECT DISTINCT s.Global_Users_ID, FIRST_NAME || ' ' || LAST_NAME as HCP_NAME,
        S.session_created_time, S.created_dt_key AS session_date, c.country_text AS country_name
        FROM dwh.FACT_Session_vw S, dwh.DIM_Users_vw U, dwh.dim_country_vw c
        WHERE s.GLOBAL_USERS_ID = u.global_users_id
        AND u.locale_id = c.countries_id
        AND S.ACTIVE = 1
        AND U.SUB_ROLES_ID IN ('SUBROLE2','SUBROLE3')
        AND U.ACTIVE = 1
        AND U.IS_DELETED = 0
        AND u.locale_id in (1,3,2,4,5,9,10,11,12,13,6,17,18,19,20,21,22,23,24,25,26,27,29,30,32,33,34,35,36)
        and c.active=1
        AND NOT(UPPER(U.FIRST_NAME || ' ' || U.LAST_NAME) SIMILAR TO '%(_OQ|OQ_|_oq|oq_|_DMY|DMY_|_dmy|dmy_|OQ|DUMMY|Dummy|dummy|TEST|test|Test|dmy|DCF-CUSTSRVC-CA|DCF-CUSTSRVC-UK|DCF-CUSTSRVC-US|DCF-CUSTSRVC-FR|DCF-TIER3-MX|DCF-TIER3-QA|DCF-TIER3-DZ|DCF-TIER3-CO|DCF-TIER3-BR|DCF-TIER3-UAE|DCF-TIER3-CL|DCF-TIER3-AR|DCF-TIER3-IN|DCF-TIER3-US)%')

        '''
        df_hcp_sessions =redshift_to_pandas(hcp_sessions_allcountries_query)
        rows, columns = df_hcp_sessions.shape
        header = ['GLOBAL_USERS_ID', 'HCP_NAME', 'session_created_time','SESSION_DATE','COUNTRY_NAME']
        df_hcp_sessions.columns = header
        df_hcp_sessions = df_hcp_sessions[['GLOBAL_USERS_ID', 'HCP_NAME', 'SESSION_DATE', 'COUNTRY_NAME']]
        df_hcp_sessions['SESSION_DATE'] = df_hcp_sessions['SESSION_DATE'].apply(lambda x:dt.datetime.strptime(str(x),'%Y%m%d').strftime('%m/%d/%Y'))
        df_hcp_sessions['MONTH'] = df_hcp_sessions['SESSION_DATE'].apply(lambda x:dt.datetime.strptime(str(x),'%m/%d/%Y').strftime('%B'))
        df_hcp_sessions = df_hcp_sessions[['GLOBAL_USERS_ID', 'HCP_NAME', 'SESSION_DATE', 'MONTH', 'COUNTRY_NAME']]
        df_hcp_sessions['MONTH'] = df_hcp_sessions['MONTH'].apply(lambda x:x.lower())
        print(df_hcp_sessions.shape)
        #print(df_hcp_sessions[df_hcp_sessions['COUNTRY_NAME']=='Japan'].shape)
        df_hcp_sessions_pivot = df_hcp_sessions[['MONTH', 'GLOBAL_USERS_ID']]
     
        #df_hcp_sessions_pivot = df_hcp_sessions_pivot.pivot_table(df_hcp_sessions_pivot, index = ['MONTH', 'GLOBAL_USERS_ID'],aggfunc=np.count_nonzero)
        df_hcp_sessions_pivot = df_hcp_sessions_pivot.pivot_table(df_hcp_sessions_pivot, index = 'MONTH',aggfunc=np.count_nonzero)
        df_hcp_sessions_pivot.reset_index(inplace=True)
     
        logger.info("{app_name}: hcp_sessions Dataframe Complete".format(app_name=app_name))
##############################################monthly_transfers###############################################################
        #Read the all_clinics_transfers_monthly.csv excel file generated by Talend job
        monthly_transfer_query = '''SELECT TOTAL_HCPS,TOTAL_PATIENTS,Clinic_Code,CLINIC_NAME,Country_Name,CLINIC_CREATED_DATE, total_uploads_by_hcp,HCP_UPLOADS, Last_upload_date,nb_tests_current_month,nb_tests,nb_tests_ytd,nb_last_14_days_active_users,Perc_of_Active_users_14d
         FROM (
        WITH BG_READINGS AS
        (SELECT 
        COUNT (DISTINCT P.global_users_id) as patient_count,
        /* Change request from Bernard to get tests for the clinic patients HELP-94409  --START*/    
        COUNT(distinct case when to_date(reading_dt_key,'YYYYMMDD') between last_day(dateadd(month,-2,GETDATE()))+1 and last_day(dateadd(month,-1,GETDATE())) then bg_readings_log_id else null end) as nb_tests_current_month,
        COUNT(distinct case when to_date(reading_dt_key,'YYYYMMDD') between '1900-01-01' and last_day(dateadd(month,-1,GETDATE())) then bg_readings_log_id else null end) as nb_tests,
        /* Change request from Bernard and Patricia to get YTD tests for clinic patients --START*/
        COUNT(distinct case when to_date(reading_dt_key,'YYYYMMDD') between cast(date_trunc('year',last_day(dateadd(month,-1,GETDATE()))) as date)  and last_day(dateadd(month,-1,GETDATE())) then bg_readings_log_id else null end) as nb_tests_ytd,
        /* Change request from Bernard and Patricia to get YTD tests for clinic patients --END*/
        /* Change request from Bernard to get tests for the clinic patients HELP-94409  --END*/   
        cl.clinics_id, 
        cl.clinic_code,
        cl.name,
        C.COUNTRY_TEXT, 
        cl.created_dt_key 
                FROM
                dwh.dim_clinics_vw cl
                INNER JOIN 
                    (SELECT
                         clinics_id ,
                         MAX(coalesce(updated_dt_key,created_dt_key)) AS MaxDateTime
                    FROM dwh.dim_clinics_vw
                    GROUP BY clinics_id) groupedtt2
                    ON cl.clinics_id = groupedtt2.clinics_id
                        /*      Changed by Amey on 2021/04/28
                            Changing the join condition to coalesce to dummy value to avoid join break */
                        AND coalesce(coalesce(cl.updated_dt_key,cl.created_dt_key),'12341234') = coalesce(groupedtt2.MaxDateTime,'12341234')
                INNER JOIN dwh.FACT_Patient_clinics_vw P
                    ON P.clinics_id = cl.clinics_id
                        AND P.ACTIVE = 1
                /* Change request from Bernard to get tests for the clinic patients HELP-94409 --START*/        
                INNER JOIN dwh.FACT_BG_Readings_log_vw bg
                  ON P.global_users_id = bg.global_users_id 
                /* Change request from Bernard to get tests for the clinic patients HELP-94409  --END*/      
                INNER JOIN dwh.dim_COUNTRY_vw C
                    ON cl.locale_id = C.COUNTRIES_ID
                        AND C.ACTIVE = 1 and cl.locale_id in (1,3,2,4,5,9,10,11,12,13,6,17,18,19,20,21,22,23,24,25,26,27,29,30,32,33,34,35,36)
                 /* Locale_id 26 added as a part of tokyo data ingestion by Aditya */
                WHERE NOT(UPPER(CL.NAME) SIMILAR TO '%(_OQ|OQ_|_oq|oq_|_DMY|DMY_|_dmy|dmy_|OQ|DUMMY|Dummy|dummy|TEST|test|Test|dmy|DCF-CUSTSRVC-CA|DCF-CUSTSRVC-UK|DCF-CUSTSRVC-US|DCF-CUSTSRVC-FR|DCF-TIER3-MX|DCF-TIER3-QA|DCF-TIER3-DZ|DCF-TIER3-CO|DCF-TIER3-BR|DCF-TIER3-UAE|DCF-TIER3-CL|DCF-TIER3-AR|DCF-TIER3-IN|DCF-TIER3-US)%')
                GROUP BY  cl.locale_id, cl.clinics_id,cl.clinic_code, cl.name, C.COUNTRY_TEXT, CL.CREATED_DT_KEY)
                
        select hcp_count as Total_HCPs, patient_count as Total_Patients, clinics_t.clinic_code, name as Clinic_Name, COUNTRY_TEXT as country_name, clinics_t.clinics_id,
                created_dt_key as Clinic_Created_Date, clinics_transfer_t.total_uploads_by_hcp, clinics_patients_t.total_uploads_by_patient as HCP_UPLOADS,
                last_upload_date,nb_tests_current_month,nb_tests,/*Change request from bernard HELP-114331*/nb_tests_ytd,last_14_days_active_users.patientsActivelast14days as nb_last_14_days_active_users, 
                (last_14_days_active_users.patientsActivelast14days/(patient_count*1.0))*100 AS Perc_of_Active_users_14d from
                (SELECT COUNT(DISTINCT h.global_users_id) as hcp_count, COUNT (DISTINCT P.global_users_id) as patient_count,
                /* Change request from Bernard to get tests for the clinic patients HELP-94409  --START*/    
                MAX(x.nb_tests_current_month) as nb_tests_current_month,
                MAX(x.nb_tests) as nb_tests,
                /* Change request from Bernard and Patricia to get YTD tests for clinic patients --START*/
                MAX(x.nb_tests_ytd) as nb_tests_ytd,
                /* Change request from Bernard and Patricia to get YTD tests for clinic patients --END*/
                /* Change request from Bernard to get tests for the clinic patients HELP-94409  --END*/   
                cl.clinics_id, cl.clinic_code,cl.name,C.COUNTRY_TEXT, cl.created_dt_key 
                FROM
                dwh.dim_clinics_vw cl
                INNER JOIN 
                    (SELECT
                         clinics_id ,
                         MAX(coalesce(updated_dt_key,created_dt_key)) AS MaxDateTime
                    FROM dwh.dim_clinics_vw
                    GROUP BY clinics_id) groupedtt2
                    ON cl.clinics_id = groupedtt2.clinics_id
                        /*      Changed by Amey on 2021/04/28
                            Changing the join condition to coalesce to dummy value to avoid join break */
                        AND coalesce(coalesce(cl.updated_dt_key,cl.created_dt_key),'12341234') = coalesce(groupedtt2.MaxDateTime,'12341234')
                        left join dwh.dim_hcp_vw h
                        ON h.clinics_id = cl.clinics_id
                        AND cl.IS_DELETED = false
                        AND H.IS_DELETED = false
                LEFT JOIN dwh.FACT_Patient_clinics_vw P
                    ON P.clinics_id = cl.clinics_id
                        AND P.ACTIVE = 1
                /* Change request from Bernard to get tests for the clinic patients HELP-94409 --START*/        
                LEFT JOIN BG_READINGS x
                  ON cl.clinics_id = x.clinics_id
                /* Change request from Bernard to get tests for the clinic patients HELP-94409  --END*/      
                JOIN dwh.dim_COUNTRY_vw C
                    ON cl.locale_id = C.COUNTRIES_ID
                        AND C.ACTIVE = 1 and cl.locale_id in (1,3,2,4,5,9,10,11,12,13,6,17,18,19,20,21,22,23,24,25,26,27,29,30,32,33,34,35,36)
                 /* Locale_id 26 added as a part of tokyo data ingestion by Aditya */
                WHERE NOT(UPPER(CL.NAME) SIMILAR TO '%(_OQ|OQ_|_oq|oq_|_DMY|DMY_|_dmy|dmy_|OQ|DUMMY|Dummy|dummy|TEST|test|Test|dmy|DCF-CUSTSRVC-CA|DCF-CUSTSRVC-UK|DCF-CUSTSRVC-US|DCF-CUSTSRVC-FR|DCF-TIER3-MX|DCF-TIER3-QA|DCF-TIER3-DZ|DCF-TIER3-CO|DCF-TIER3-BR|DCF-TIER3-UAE|DCF-TIER3-CL|DCF-TIER3-AR|DCF-TIER3-IN|DCF-TIER3-US)%')
                GROUP BY  cl.locale_id, cl.clinics_id,cl.clinic_code, cl.name, C.COUNTRY_TEXT, CL.CREATED_DT_KEY) as clinics_t
                LEFT JOIN 
                (select count(*) as total_uploads_by_hcp, clinics_id  from (
                select distinct d.uploaded_by, d.transaction_dt_key,d.transaction_time, h.clinics_id 
                from dwh.fact_data_xfer_log_vw d, dwh.dim_hcp_vw h,
                (select to_char(month_start_date,'Mon YYYY') as month_year,
                 to_char(month_start_date,'YYYYMMDD') as month_start,to_char(dateadd(month,1,month_start_date)-1,'YYYYMMDD') as month_end from dwh.stg_calendar
                 where month_start_date=add_months(date_trunc('month', current_date),-1)) cal
                where d.uploaded_by = h.global_users_id
                and h.is_deleted = false
                and d.transaction_dt_key between cal.month_start and cal.month_end) group by clinics_id) as clinics_transfer_t
                ON clinics_t.clinics_id = clinics_transfer_t.clinics_id 
                LEFT JOIN
                (select count(*) as total_uploads_by_patient, clinics_id  from (
                select distinct d.uploaded_by, d.transaction_dt_key, d.transaction_time, p.clinics_id 
                from dwh.fact_data_xfer_log_vw d, dwh.FACT_Patient_clinics_vw p,
                (select to_char(month_start_date,'Mon YYYY') as month_year,
                 to_char(month_start_date,'YYYYMMDD') as month_start,to_char(dateadd(month,1,month_start_date)-1,'YYYYMMDD') as month_end from dwh.stg_calendar
                 where month_start_date=add_months(date_trunc('month', current_date),-1)) cal
                where d.uploaded_by = p.global_users_id
                and d.transaction_dt_key between cal.month_start and cal.month_end) group by clinics_id) as clinics_patients_t
                ON clinics_t.clinics_id = clinics_patients_t.clinics_id 
                LEFT JOIN
                (select max(transaction_dt_key) as last_upload_date, clinics_id from 
                (select distinct transaction_dt_key, transaction_time, clinics_id from (
                select d.uploaded_by, d.transaction_dt_key,d.transaction_time, h.clinics_id 
                from dwh.fact_data_xfer_log_vw d, dwh.dim_hcp_vw h  
                where d.uploaded_by = h.global_users_id
                and h.is_deleted = false
                union 
                select d.uploaded_by, d.transaction_dt_key, d.transaction_time, P.clinics_id 
                from dwh.fact_data_xfer_log_vw d, dwh.FACT_Patient_clinics_vw P 
                where d.uploaded_by = P.global_users_id
                )) group by clinics_id) as last_upload_date_t
                ON clinics_t.clinics_id = last_upload_date_t.clinics_id
                /* Change request from Bernard to get tests for the clinic patients HELP-94409 */
                left join (SELECT p.clinics_id,count(DISTINCT(p.global_users_id)) as patientsActivelast14days 
                from dwh.FACT_Patient_clinics_vw p left join dwh.fact_data_xfer_log_vw d
                      on p.global_users_id = d.uploaded_by
                        WHERE trunc(DATE (transaction_dt_key)) <= Trunc(date_trunc('month',CURRENT_DATE) -INTERVAL '1 day')
                      AND  trunc(DATE (transaction_dt_key)) >= Trunc(date_trunc('month',CURRENT_DATE) -INTERVAL '15 day')
                      AND  SRC_APPLICATION_NAME IN ('REVEAL_MOBILE_ANDROID','REVEAL_MOBILE_IOS','REVEAL_MOBILE')
                      And p.active='1' group by 1) as last_14_days_active_users
                      on clinics_t.clinics_id = last_14_days_active_users.clinics_id 
                ORDER BY country_name,clinic_code
                ) ;
        '''
        df_monthly_transfer=redshift_to_pandas(monthly_transfer_query)
        rows, columns = df_monthly_transfer.shape
        print("df_monthly_transfer.shape",df_monthly_transfer.shape)
        header = ['TOTAL_HCPS','TOTAL_PATIENTS','Clinic_Code','CLINIC_NAME','Country_Name','CLINIC_CREATED_DATE', 'Total Uploads by HCP','Total Uploads by Patient', 'Last_upload_date','nb_tests_current_month','nb_tests','nb_tests_ytd','nb_last_14_days_active_users','Perc_of_Active_users_14d']
        print("header",len(header))
        df_monthly_transfer.columns = header
        df_monthly_transfer.fillna(0, inplace=True)
        df_monthly_transfer["Total Uploads"] = df_monthly_transfer["Total Uploads by HCP"] + df_monthly_transfer["Total Uploads by Patient"]
        df_monthly_transfer["Total Uploads by HCP %"] =  round((df_monthly_transfer["Total Uploads by HCP"]/df_monthly_transfer["Total Uploads"]) * 100, 2)
        df_monthly_transfer["Total Uploads by Patient %"] = round((df_monthly_transfer["Total Uploads by Patient"]/df_monthly_transfer["Total Uploads"]) * 100, 2)
        df_monthly_transfer["Total Uploads %"] = df_monthly_transfer["Total Uploads by HCP %"] + df_monthly_transfer["Total Uploads by Patient %"]
        df_monthly_transfer = df_monthly_transfer.fillna(0)
        print(df_monthly_transfer.shape)
        df_monthly_transfer = pd.pivot_table(df_monthly_transfer,index=["Country_Name","Clinic_Code","CLINIC_NAME"])
        df_monthly_transfer = df_monthly_transfer[["Total Uploads by HCP", "Total Uploads by Patient", "Total Uploads","Total Uploads by HCP %", "Total Uploads by Patient %", "Total Uploads %"]]
        #df_monthly_transfer ["nb_tests_ytd"] = 10
        df_monthly_transfer.fillna(0, inplace=True)
        df_monthly_transfer_final = df_monthly_transfer.stack() 
            
        logger.info("{app_name}: monthly_transfer Dataframe Complete".format(app_name=app_name))
#############################################################monthly_uploads_by_country###########################################################
        df_monthly_transfer1=redshift_to_pandas(monthly_transfer_query)
        rows, columns = df_monthly_transfer1.shape
        header = ['TOTAL_HCPS','TOTAL_PATIENTS','Clinic_Code','CLINIC_NAME','COUNTRY_NAME','CLINIC_CREATED_DATE', 'Total Uploads by HCP','Total Uploads by Patient', 'Last_upload_date','nb_tests_current_month','nb_tests','nb_tests_ytd','nb_last_14_days_active_users','Perc_of_Active_users_14d']

        df_monthly_transfer1.columns = header
       
        #df_monthly_transfer = df_monthly_transfer.rename(columns={'hcp_count':'TOTAL_HCPS', 'patient_count':'TOTAL_PATIENTS', 'Clinic_Code':'Clinic_Code', 'name':'CLINIC_NAME', 'COUNTRY_TEXT':'COUNTRY_NAME', 'created_dt_key':'CLINIC_CREATED_DATE','total_uploads_by_hcp':'Total Uploads by HCP','total_uploads_by_patient':'Total Uploads by Patient'})
        df_monthly_transfer1.fillna(0, inplace=True)
        df_monthly_transfer1 = df_monthly_transfer1.fillna(0)
        df_monthly_transfer1 = df_monthly_transfer1[["COUNTRY_NAME", "Total Uploads by HCP", "Total Uploads by Patient"]]
        print(df_monthly_transfer1.shape)
        df_monthly_transfer_pivot = pd.pivot_table(df_monthly_transfer1,index=["COUNTRY_NAME"], aggfunc=np.sum)
        df_monthly_transfer_pivot.reset_index(inplace=True)
        df_monthly_transfer_pivot["Total Uploads"] = df_monthly_transfer_pivot["Total Uploads by HCP"] + df_monthly_transfer_pivot["Total Uploads by Patient"]
        df_monthly_transfer_pivot["Total Uploads by HCP %"] =  round((df_monthly_transfer_pivot["Total Uploads by HCP"]/df_monthly_transfer_pivot["Total Uploads"]) * 100, 2)
        df_monthly_transfer_pivot["Total Uploads by Patient %"] = round((df_monthly_transfer_pivot["Total Uploads by Patient"]/df_monthly_transfer_pivot["Total Uploads"]) * 100, 2)
        df_monthly_transfer_pivot["Total Uploads %"] = df_monthly_transfer_pivot["Total Uploads by HCP %"] + df_monthly_transfer_pivot["Total Uploads by Patient %"]
        logger.info("{app_name}: monthly_transfer_pivot Dataframe Complete".format(app_name=app_name))

#########################################################get_devices_sheet_by_clinics################################################################   
       #Read the all_clinics_transmission_sets_monthly.csv excel file generated by Talend job
        get_devices_sheet_by_clinics_query='''SELECT COUNT (distinct TRANSMISSION_SETS_ID) AS Transmission_Sets_Count,
          COUNT (Distinct GLOBAL_USERS_ID) AS Global_Users_ID_Count,
          DEVICE_TYPES_LOOKUP_ID AS Device_ID,
          DEVICE_TEXT,
          Country_ID,
          COUNTRY, clinic_code from ((select distinct t.transmission_sets_id, t.global_users_id ,T.DEVICE_TYPES_LOOKUP_ID, t.submission_dt_key, t.submission_time, p.clinics_id, cl.clinic_code,T.DEVICE_TYPES_LOOKUP_ID AS Device_ID,
          D.DEVICE_TEXT, U.LOCALE_ID AS Country_ID, C.COUNTRY_TEXT AS COUNTRY 
          FROM dwh.fact_TRANSMISSION_SETS_vw T, 
          dwh.dim_USERS_vw U,
          dwh.dim_country_vw C, dwh.fact_patient_clinics_vw p,dwh.dim_clinics_vw cl,
          dwh.dim_DEVICE_TYPES_LOOKUP_vw D,
          (select to_char(month_start_date,'Mon YYYY') as month_year,
          to_char(month_start_date,'YYYYMMDD') as month_start,to_char(dateadd(month,1,month_start_date)-1,'YYYYMMDD') as month_end from dwh.stg_calendar
          where month_start_date=add_months(date_trunc('month', current_date),-1)) cal
          where t.DEVICE_TYPES_LOOKUP_ID = d.DEVICE_TYPES_LOOKUP_ID
          and u.LOCALE_ID = c.countries_id
          and t.global_users_id = p.global_users_id
          and p.clinics_id=cl.clinics_id
          and t.global_users_id = u.global_users_id
          and u.is_deleted = False
          and t.is_deleted = False
          AND T.created_dt_key between cal.month_start and cal.month_end
          and u.locale_id in (1,3,2,4,5,9,10,11,12,13,6,17,18,19,20,21,22,23,24,25,26,27,29,30,32,33,34,35,36)
              /* Locale_id 26 added as a part of tokyo data ingestion by Aditya */
          )
        union
        (select distinct t.transmission_sets_id, t.global_users_id ,T.DEVICE_TYPES_LOOKUP_ID, t.submission_dt_key, t.submission_time, p.clinics_id,cl.clinic_code, T.DEVICE_TYPES_LOOKUP_ID AS Device_ID,
          D.DEVICE_TEXT, U.LOCALE_ID AS Country_ID, C.COUNTRY_TEXT AS COUNTRY 
          FROM dwh.fact_TRANSMISSION_SETS_vw T, 
          dwh.dim_USERS_vw U,
          dwh.dim_country_vw C, dwh.dim_hcp_vw p,dwh.dim_clinics_vw cl,
          dwh.dim_DEVICE_TYPES_LOOKUP_vw D,
          (select to_char(month_start_date,'Mon YYYY') as month_year,
          to_char(month_start_date,'YYYYMMDD') as month_start,to_char(dateadd(month,1,month_start_date)-1,'YYYYMMDD') as month_end from dwh.stg_calendar
          where month_start_date=add_months(date_trunc('month', current_date),-1)) cal
          where t.DEVICE_TYPES_LOOKUP_ID = d.DEVICE_TYPES_LOOKUP_ID
          and u.LOCALE_ID = c.countries_id
          and t.global_users_id = p.global_users_id
          and t.global_users_id = u.global_users_id
          and p.clinics_id=cl.clinics_id
          and u.is_deleted = False
          and t.is_deleted = False
          AND T.created_dt_key between cal.month_start and cal.month_end
          and u.locale_id in (1,3,2,4,5,9,10,11,12,13,6,17,18,19,20,21,22,23,24,25,26,27,29,30,32,33,34,35,36)
           /* Locale_id 26 added as a part of tokyo data ingestion by Aditya */
          ))
          GROUP BY  DEVICE_TYPES_LOOKUP_ID, Country_ID, COUNTRY, DEVICE_TEXT, clinic_code'''
        df = redshift_to_pandas(get_devices_sheet_by_clinics_query)
        rows, columns = df.shape
        print("df.shape",df.shape)
        header = ['Transmission_Sets_Count', 'Global_Users_ID_Count', 'Device_ID', "device_text","Locale_ID", "COUNTRY", "Clinic_Code"]
        df.columns = header
        df = df[['Transmission_Sets_Count', 'Global_Users_ID_Count', 'Device_ID', "device_text", "COUNTRY" ]]
        df = pd.pivot_table(df,index=["COUNTRY","Device_ID", "device_text"], aggfunc=np.sum)
        df2 = df.reset_index()
        print("df2.shape",df2.shape)
        df3 = pd.DataFrame()
        for i in df2.COUNTRY.unique():
            df5 = pd.DataFrame()
            df5 = df5.append(df2[df2.COUNTRY == i])
            df5 = df5.append({'COUNTRY':'', 'Device_ID':'','device_text':'Total','Global_Users_ID_Count':df5['Global_Users_ID_Count'].sum(),'Transmission_Sets_Count':df5['Transmission_Sets_Count'].sum()}, ignore_index=True)
            Total_devices = df5.loc[df5.device_text == 'Total']['Global_Users_ID_Count']
            Total_transmissions = df5.loc[df5.device_text == 'Total']['Transmission_Sets_Count']
            df5['% of Total Devices'] = df5.apply(lambda row: round((row.Global_Users_ID_Count/ Total_devices)*100,2), axis = 1) 
            df5['% of Total Transmissions'] = df5.apply(lambda row: round((row.Transmission_Sets_Count/ Total_transmissions)*100,2), axis = 1) 
            df5 = df5[['COUNTRY', 'Device_ID', 'device_text', 'Global_Users_ID_Count', '% of Total Devices', 'Transmission_Sets_Count', '% of Total Transmissions']]
            df3 = df3.append(pd.Series(), ignore_index=True)
            df3 = df3.append(df5)
        df3 = df3[['COUNTRY','Device_ID','device_text','Global_Users_ID_Count', '% of Total Devices','Transmission_Sets_Count','% of Total Transmissions']]
        df3.fillna('', inplace=True)
        df_updated = df3.replace(to_replace ='OneTouch<sup>&#0174;</sup> ', value = '', regex = True) 
        df_updated = df_updated.replace(to_replace='&#8482;', value = '', regex = True) 
        print(df_updated.shape)
        df_updated.set_index(['COUNTRY','Device_ID','device_text'], inplace=True)
        
        
        logger.info("{app_name}: devices_sheet_by_clinics Dataframe Complete".format(app_name=app_name))
########################################################get_hcp_patient_count####################################################################
        df_hcp_patient_count =  redshift_to_pandas(monthly_transfer_query)
        rows, columns = df_hcp_patient_count.shape
        print(rows, columns)
        header = ['Total_HCPs','Total_Patients','Clinic_Code','Clinic_Name','Country_Name','Clinic_Created_Date', 'Total_uploads_by_hcp','Total_uploads_by_patient', 'Last_upload_date','nb_tests_current_month','nb_tests','nb_tests_ytd','nb_last_14_days_active_users','Perc_of_Active_users_14d']
        df_hcp_patient_count.columns = header
        df_hcp_patient_count['Clinic_Created_Date'] = pd.to_datetime(df_hcp_patient_count['Clinic_Created_Date'], errors='coerce', format='%Y%m%d').dt.strftime('%m/%d/%Y')
        df_hcp_patient_count['Last_upload_date'] = pd.to_datetime(df_hcp_patient_count['Last_upload_date'], errors='coerce', format='%Y%m%d').dt.strftime('%m/%d/%Y')
        print(df_cm_address.shape)
        df_cm_address1 = df_cm_address.drop_duplicates(subset=['Clinic_Code'])
        print(df_cm_address1.shape)
        df_merge = pd.merge(df_hcp_patient_count, df_cm_address1[['Clinic_Code', 'ZIPCODE']], on = 'Clinic_Code', how = 'left')
        #Change request from Bernard to add 2 new fields HELP-94409
        print(df_merge.shape)
        print(df_hcp_patient_count.shape)
        print("1")
        df_merge = df_merge[['Total_HCPs', 'Total_Patients', 'Clinic_Code', 'Clinic_Name', 'ZIPCODE', 'Country_Name', 'Clinic_Created_Date', 'Last_upload_date', 'Total_uploads_by_hcp' ,'nb_tests_current_month','nb_tests','nb_tests_ytd','nb_last_14_days_active_users','Perc_of_Active_users_14d']]
        print(df_merge.shape)
        logger.info("{app_name}: Users HCPs Dataframe Complete".format(app_name=app_name))
##############################################################################################################################################
        #Write to excel file
        timestampStr = get_today_date()
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(output_report_name)

            writer = pd.ExcelWriter(temporary_filename,engine='xlsxwriter')
            #df_cm_address = df_cm_address
            #df_hcp_sessions= df_hcp_sessions
            #df_hcp_sessions_pivot = df_hcp_sessions_pivot
            df_hcp_patient_count = df_merge
            #df_monthly_transfer_final = df_monthly_transfer_final
            #df_monthly_transfer_pivot = df_monthly_transfer_pivot
            df_monthly_devices = df_updated
            df_hcp_patient_count.replace({'NaT': 'NA'}, inplace = True)
            df_hcp_patient_count.fillna("", inplace = True)
            df_cm_address.to_excel(writer, sheet_name = 'ClinicManagers_Address', index = False)
            print("df1",df_cm_address.shape)
            df_hcp_sessions.to_excel(writer, sheet_name = 'HCP_Sessions', index = False)
            print("df2",df_hcp_sessions.shape)
            df_hcp_sessions_pivot.to_excel(writer, sheet_name = 'HCP_Sessions', startrow = 2, startcol = 7, index = False)
            print("df3",df_hcp_sessions_pivot.shape)
            print(df_hcp_sessions_pivot.head(5))
            df_hcp_patient_count.to_excel(writer, sheet_name = 'HCP PATIENT COUNT', index =  False)
            print("df4",df_hcp_patient_count.shape)
            df_monthly_transfer_final.to_excel(writer, sheet_name = 'Monthly_data_upload', index = True)
            print("df5",df_monthly_transfer_final.shape)
            df_monthly_transfer_pivot.to_excel(writer, sheet_name = 'Monthly_data_upload', index = False, startrow = 2, startcol = 6)
            print("df6",df_monthly_transfer_pivot.shape)
            df_monthly_devices.to_excel(writer, sheet_name = 'Uploaded_device_data', index = True)
            print("df7",df_monthly_devices.shape)
            writer.save()
        logger.info("{app_name}: First Phase of Excel Complete".format(app_name=app_name))
        # In[ ]:
        column_headers=('A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X')
        fontStyle = Font(name="Calibri Light", size=11, color=colors.BLACK)
        header_fontStyle = Font(name="Calibri Light", size=11, color=colors.BLACK, bold=True)   
        #Open in pyxl
        #Open 1st Sheet in pyxl
        wb = openpyxl.load_workbook(filename = temporary_filename)
        for ws in wb.worksheets:

            header=1
            for row in ws:
                for cell in row:
                    if header == 1:
                        ws[cell.coordinate].font=header_fontStyle
                    else:
                        ws[cell.coordinate].font=fontStyle   
                header=0     

            for i,col in enumerate(ws.columns):
                max_length = 0
                column = column_headers[i] # Get the column name
                for cell in col:
                    try: # Necessary to avoid error on empty cells
                        if len(str(cell.value)) > max_length and len(str(cell.value))!=100:
                            max_length = len(cell.value)                       
                    except:
                        pass
                    #Change request from Bernard to add 2 new fields HELP-94409
                    adjusted_width = (max_length + 5)
                    ws.column_dimensions[column].width = adjusted_width
        
      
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
        #v_raw_folder_name=file_name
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
    
