import io
import boto3, botocore
from datetime import datetime
from dateutil import parser
import pytz
import sftp_citrix_common
import json
from io import StringIO
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError
import re

control_dyn = boto3.resource('dynamodb')
s3 = boto3.resource('s3')
client = boto3.client('s3')
secretsmanagerclient = boto3.client('secretsmanager')
glue_client = boto3.client("glue")
sns_client = boto3.client('sns')


logdatetime = str(datetime.today().strftime("%Y-%m-%d %H:%M:%S"))
loaddatetime = str(datetime.now())

#### To be MODIFIED in RESPECTIVE Environments as per discussion with Sri ###
#success_arn_topic = "arn:aws:sns:us-east-1:711121657991:sp-gtn-sns-topic-success"
#failure_arn_topic = "arn:aws:sns:us-east-1:711121657991:sp-gtn-sns-topic-failure"
#success_arn_topic = "arn:aws:sns:us-east-1:478596192895:sp-gtn-sns-topic-success"
#failure_arn_topic = "arn:aws:sns:us-east-1:478596192895:sp-gtn-sns-topic-failure"
#lfs-nonprod-gtn-sns-topic-success 
#lfs-nonprod-gtn-sns-topic-failure 
#success_arn_topic = f"arn:aws:sns:${v_aws_region}:${v_aws_account}:lfs-${v_env}-gtn-sns-topic-success"
#failure_arn_topic = f"arn:aws:sns:${v_aws_region}:${v_aws_account}:lfs-${v_env}-gtn-sns-topic-failure"

v_app = "lh"
v_topic_name_pattern='-sns-topic-'


def get_sns_topic_details(topic_name_pattern='-sns-topic-',env='nonprod',app='lh'):
    # Create an SNS client
    sns_client = boto3.client('sns')

    # List all SNS topics
    response = sns_client.list_topics()
    # print("response['Topics']:",response['Topics'])

    # Extract the list of topic ARNs
    topic_arns = [topic['TopicArn'] for topic in response['Topics']]
    # print("topic_arns:",topic_arns)

    topic_name_pattern_final="-"+env+topic_name_pattern
    
    # Filter the topic ARNs based on the pattern
    matching_topic_arns = [arn for arn in topic_arns if topic_name_pattern_final in arn.split(":")[-1] and arn.split(":")[-1].startswith(app+"-") and (
                arn.split(":")[-1].endswith("-success") or arn.split(":")[-1].endswith("-failure"))]
    print("matching_topic_arns:", matching_topic_arns)

    matching_topic_arns_dict = {v.split("-")[-1] + "_arn_topic": v for v in matching_topic_arns}

    success_arn_topic = matching_topic_arns_dict["success_arn_topic"]
    print("success_arn_topic:", success_arn_topic)

    failure_arn_topic = matching_topic_arns_dict["failure_arn_topic"]
    print("failure_arn_topic:", failure_arn_topic)
    return success_arn_topic, failure_arn_topic
    

#success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern,v_env,v_app)
#print("message_content: SNS Topics in use are:",success_arn_topic, failure_arn_topic)

#####################################################################################
#Establish cetrix sftp connection using secretsmanagerclient
#return ftp_client
#####################################################################################
def get_sftp_client_conn(v_env):
    secret_name = f"lh-{v_env}-sm-citrix-sftp"
    sftp_conn_dtls = get_sftp_conn_dtls(secret_name)
    ftp_client = sftp_citrix_common.ImplicitFTP_TLS()
    ftp_client.connect(host=sftp_conn_dtls.get('sftp_host'), port=int(sftp_conn_dtls.get('sftp_port')))
    ftp_client.login(user=sftp_conn_dtls.get('sftp_username'), passwd=sftp_conn_dtls.get('sftp_password'))
    ftp_client.prot_p()
    return ftp_client
 
#####################################################################################
#Get sftp uploaded file timestamp
#param : ftp_client
#param : sftp_file_name
#return utc_timestamp
#####################################################################################   
def get_sftp_file_timestamp(ftp_client, sftp_file_name):
    remote_file_timestamp = ftp_client.sendcmd("MDTM " + sftp_file_name)[4:].strip()
    mod_time = str(parser.parse(remote_file_timestamp))
    utc_timestamp = datetime.strptime(mod_time,'%Y-%m-%d %H:%M:%S').astimezone(pytz.timezone('US/Eastern')).strftime("%Y-%m-%d %H:%M:%S")
    return utc_timestamp

#####################################################################################
#Write sftp file into s3 bucket
#param : ftp_client
#param : sftp_file_name
#param : bucket_name
#param : bucket_path
#param : file_name
#return flg
##################################################################################### 
def s3_write(ftp_client, sftp_file_name, bucket_name, bucket_path, file_name):
    flg = False
    error_msg = ''
    try:
        ftp_file = io.BytesIO()
        ftp_client.retrbinary("RETR " + sftp_file_name, ftp_file.write)
        ftp_file.seek(0)
        s3.Object(bucket_name, bucket_path+ file_name).put(Body=ftp_file)
        flg = True
    except botocore.exceptions.ClientError as e:
       if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(bucket_name,str(e.response['Error']['Message']))
    return flg,error_msg

#####################################################################################
#Get sftp connection details(host,port,username,password) from secretsmanag
#param : ftp_client
#param : sftp_file_name
#param : bucket_name
#param : bucket_path
#param : file_name
#return secret_json
#####################################################################################    
def get_sftp_conn_dtls(secret_name):
    secret_json = ''
    try:
        get_secret_value_response = secretsmanagerclient.get_secret_value(
            SecretId=secret_name
            )
        secret_string = get_secret_value_response['SecretString']
        secret_json = json.loads(secret_string)
    except ClientError as e:
        raise e
    return secret_json

###########################################################################################
#Connect cetrix sftp and read files path, file names and retrus the files list as directory
#param : ftp_client
#param : file_path
#param : file_folder
#param : file_name
#return sftp_file_path
############################################################################################      
##def sftp_files_dtls(ftp_client, file_path, file_folder, file_name):
##    ftp_client.cwd(file_path)
##    sftp_flie_path = ftp_client.nlst()
##    print("sftp_flie_path=====>",sftp_flie_path)
##    year = str(datetime.now().year)
##    sftp_folder_name=''
##    sftp_file_path = {}
##    inc = 0
##    for folder_name in sftp_flie_path:
##        if file_folder in folder_name:
##            ftp_client.cwd(file_path+folder_name+"/")
##            sub_flie_path = ftp_client.nlst()
##            print("sub_flie_path=====>",sub_flie_path)
##            for sub_fld in sub_flie_path:
##                ftp_client.cwd(file_path+folder_name+"/"+sub_fld+"/")
##                sub_mnth_fld_path = ftp_client.nlst()
##                print("sub_mnth_fld_path=====>",sub_mnth_fld_path)
##                if len(sub_mnth_fld_path) > 1:
##                    upper_list = [fld_name.upper() for fld_name in sub_mnth_fld_path]
##                    result = any(file_name.upper() in name for name in upper_list)
##                    if result:
##                        for sub_mnth_fld in sub_mnth_fld_path:
##                            if file_name.upper() in sub_mnth_fld.upper() and ".zip" not in sub_mnth_fld:
##                                sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
##                                inc += 1
##                                sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld
##                    else:
##                        for sub_mnth_fld in sub_mnth_fld_path:
##                            if "." not in sub_mnth_fld:
##                                #print(sub_mnth_fld + "is a directory")
##                                sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+sub_mnth_fld+"/"
##                                ftp_client.cwd(sftp_full_path)
##                                sftp_file_lst = ftp_client.nlst()
##                                sftp_last_file = sftp_file_lst[0]
##                                if file_name.upper() in sftp_last_file.upper() and ".zip" not in sub_mnth_fld:
##                                    inc += 1
##                                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
##                        
##                elif len(sub_mnth_fld_path) == 1:
##                    target_path = sub_mnth_fld_path[0]
##                    sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+target_path+"/"
##                    ftp_client.cwd(sftp_full_path)
##                    sftp_file_lst = ftp_client.nlst()
##                    sftp_last_file = sftp_file_lst[0]
##                    inc += 1
##                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
##                elif len(sub_mnth_fld_path) == 0:
##                #elif ".zip" in sub_mnth_fld_path[0] and len(sub_mnth_fld_path)>1:
##                    #sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
##                    #inc += 1
##                    #sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld_path[0]
##    return sftp_file_path


def sftp_files_dtls(ftp_client, file_path, file_folder, file_name):
    print("Starting input file_path=",file_path)
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst()
    print("sftp_flie_path=====>",sftp_flie_path)
    year = str(datetime.now().year)
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for folder_name in sftp_flie_path:
        if file_folder in folder_name:
            ftp_client.cwd(file_path+folder_name+"/")
            sub_flie_path = ftp_client.nlst()
            print("sub_flie_path=====>",sub_flie_path)
            for sub_fld in sub_flie_path:
                print("Starting for sub_fld: ",sub_fld)
                ftp_client.cwd(file_path+folder_name+"/"+sub_fld+"/")
                sub_mnth_fld_path = ftp_client.nlst()
                print("sub_mnth_fld_path=====>",sub_mnth_fld_path)
                print("len(sub_mnth_fld_path)=",len(sub_mnth_fld_path))
                if len(sub_mnth_fld_path) > 1:
                    upper_list = [fld_name.upper() for fld_name in sub_mnth_fld_path]
                    result = any(file_name.upper() in name for name in upper_list)
                    if result:
                        for sub_mnth_fld in sub_mnth_fld_path:
                            if file_name.upper() in sub_mnth_fld.upper() and ".zip" not in sub_mnth_fld:
                                sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
                                inc += 1
                                sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld
                    else:
                        for sub_mnth_fld in sub_mnth_fld_path:
                            if "." not in sub_mnth_fld:
                                #print(sub_mnth_fld + "is a directory")
                                sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+sub_mnth_fld+"/"
                                ftp_client.cwd(sftp_full_path)
                                sftp_file_lst = ftp_client.nlst()
                                sftp_last_file = sftp_file_lst[0]
                                if file_name.upper() in sftp_last_file.upper() and ".zip" not in sub_mnth_fld:
                                    inc += 1
                                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
                    print("IF BLOCK:1 sftp_file_path:",sftp_file_path)
                elif len(sub_mnth_fld_path) == 1:
                    if ".zip" in sub_mnth_fld_path[0]:
                        sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
                        inc += 1
                        sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld_path[0]
                    else:
                        target_path = sub_mnth_fld_path[0]
                        sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+target_path+"/"
                        ftp_client.cwd(sftp_full_path)
                        sftp_file_lst = ftp_client.nlst()
                        sftp_last_file = sftp_file_lst[0]
                        inc += 1
                        sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
                    print("EL-IF BLOCK:2 sftp_file_path:",sftp_file_path)
                else:
                    print("Passing for now")

    print("Returning Final sftp_file_path:",sftp_file_path)
    return sftp_file_path
    


def sftp_files_dtls_payment_package(ftp_client, file_path, file_folder, file_name,file_pattern_to_exclude,scan_from_year=2023):
    print("Starting input file_path=",file_path)
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst() #[folder for folder in ftp_client.nlst() if " Medicaid" in folder]
    print("sftp_flie_path=====>",sftp_flie_path)
    #year = str(datetime.now().year)
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    pattern_folder = re.compile(r'\b\d{4}\b')
    ##pattern_file_name = re.compile(r'\d+_{1}[A-Z]{2} 20\d{2}Q\d.*Payment Package\.xlsx')
    pattern_file_name = re.compile(f'{file_name}')
    for folder_name in sftp_flie_path:
        if file_folder in folder_name:
            print("\n\n")
            print("**** Processing folder_name:",folder_name)
            ftp_client.cwd(file_path+"/"+folder_name+"/")
            sub_flie_path_temp = [folder for folder in ftp_client.nlst() if pattern_folder.search(folder) and len(folder) == 4]
            sub_flie_path = [fold for fold in sub_flie_path_temp if int(fold)>=scan_from_year ]
            print("sub_flie_path=====>",sub_flie_path)
            for sub_fld in sub_flie_path:
                print("Starting for sub_fld: ",sub_fld)
                ftp_client.cwd(file_path+"/"+folder_name+"/"+sub_fld+"/")
                sub_mnth_fld_path = [fold for fold in ftp_client.nlst() if '.XLSX' not in fold.upper() and '.XLS' not in fold.upper() and '.PDF' not in fold.upper()]
                print("sub_mnth_fld_path=====>",sub_mnth_fld_path)
                print("len(sub_mnth_fld_path)=",len(sub_mnth_fld_path))
                for sub_fld_further in sub_mnth_fld_path:
                    ftp_client.cwd(file_path+"/"+folder_name+"/"+sub_fld+"/"+sub_fld_further)
                    #sub_mnth_fld_path_further = [f for f in ftp_client.nlst() if file_name in f and file_pattern_to_exclude not in f and ".zip" not in f]
                    sub_mnth_fld_path_further = [f for f in ftp_client.nlst() if pattern_file_name.match(f) and file_pattern_to_exclude not in f and ".zip" not in f]
                    print("sub_mnth_fld_path_further=====>",sub_mnth_fld_path_further)
                    if len(sub_mnth_fld_path_further) > 0:
                        for sub_mnth_fld in sub_mnth_fld_path_further:
                            sftp_full_path = file_path+"/"+folder_name+"/"+sub_fld+"/"+sub_fld_further+"/"
                            inc += 1
                            print("NOTE:  sftp_full_path:",sftp_full_path ," & sub_mnth_fld:",sub_mnth_fld)
                            sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld
    print("Returning Final sftp_file_path:",sftp_file_path)
    return sftp_file_path



def sftp_files_dtls_map_breakdown(ftp_client, file_path, file_folder, file_name,v_start_YEAR,v_start_MONTH):
    print("Starting input file_path=",file_path)
    ftp_client.cwd(file_path)
    sftp_flie_path = [folder1 for folder1 in ftp_client.nlst() if folder1.lower().endswith("breakdown reports")]
    print("sftp_flie_path=====>",sftp_flie_path)
    
    sftp_flie_path_filtered = [folder2 for folder2 in sftp_flie_path if int(folder2.split(" ")[0]) >= v_start_YEAR]
    print("sftp_flie_path_filtered===============>",sftp_flie_path_filtered)
    
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for folder_name in sftp_flie_path_filtered:
        ##1. January 21 Breakdown Reports
        print("------->folder_name ------>",folder_name)
        v_current_YEAR=int(folder_name.split(" ")[0].strip()) 
        print("v_current_YEAR=>",v_current_YEAR)
        if file_folder in folder_name:
            print("1. file_folder==>",file_folder)
            ftp_client.cwd(file_path+folder_name+"/")
            print("Directory Changed..!!\n")
            sub_flie_path = [e for e in [folder3 for folder3 in ftp_client.nlst() if '.zip' not in folder3.lower()] if ((v_current_YEAR == v_start_YEAR and int(e.split(".")[0]) >= v_start_MONTH) or v_current_YEAR > v_start_YEAR )]
            print("sub_flie_path=====>",sub_flie_path)
            for sub_fld in sub_flie_path:
                print("Starting for sub_fld: ",sub_fld)
                
                if ".zip" not in sub_fld.lower():
                    ftp_client.cwd(file_path+folder_name+"/"+sub_fld+"/")
                    sub_mnth_fld_path = [f for f in ftp_client.nlst() if f.endswith(".xlsx") and f.startswith("MAP")]
                    print("sub_mnth_fld_path=====>",sub_mnth_fld_path)
                    print("len(sub_mnth_fld_path)=",len(sub_mnth_fld_path))
                    
                    if len(sub_mnth_fld_path) > 1:
                        upper_list = [fld_name.upper() for fld_name in sub_mnth_fld_path]
                        result = any(file_name.upper() in name for name in upper_list)
                        if result:
                            for sub_mnth_fld in sub_mnth_fld_path:
                                if file_name.upper() in sub_mnth_fld.upper() and ".zip" not in sub_mnth_fld:
                                    sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
                                    inc += 1
                                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld
                        else:
                            for sub_mnth_fld in sub_mnth_fld_path:
                                if "." not in sub_mnth_fld:
                                    #print(sub_mnth_fld + "is a directory")
                                    sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+sub_mnth_fld+"/"
                                    ftp_client.cwd(sftp_full_path)
                                    sftp_file_lst = ftp_client.nlst()
                                    sftp_last_file = sftp_file_lst[0]
                                    if file_name.upper() in sftp_last_file.upper() and ".zip" not in sub_mnth_fld:
                                        inc += 1
                                        sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
                        print("IF BLOCK:1 sftp_file_path:",sftp_file_path)
                    elif len(sub_mnth_fld_path) == 1:
                        if sub_mnth_fld_path[0].endswith(".xlsx"):
                            sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
                            inc += 1
                            sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld_path[0]
                        else:
                            target_path = sub_mnth_fld_path[0]
                            sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+target_path+"/"
                            ftp_client.cwd(sftp_full_path)
                            sftp_file_lst = ftp_client.nlst()
                            sftp_last_file = sftp_file_lst[0]
                            inc += 1
                            sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
                        print("EL-IF BLOCK:2 sftp_file_path:",sftp_file_path)
                    else:
                        print("As no suitable file found inside path: {},Passing for now".format(sub_fld))
                #else:
                #    sftp_full_path = file_path+folder_name+"/" #+sub_fld+"/"
                #    inc += 1
                #    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_fld
                    
    print("Returning Final sftp_fil#e_path:",sftp_file_path)
    return sftp_file_path

    
def get_incremental_fetch_variables(process_key,incremental_fetch_expr):
    variables_dict={} #'v_start_range_fy': "",'v_end_range_fy':"" ,'v_start_range_month':"",'v_end_range_month':"",'v_start_ADJITM_DT_START':"",'v_end_ADJITM_DT_START':""}
    quantity=int(incremental_fetch_expr.split("_")[0])
    unit=incremental_fetch_expr.split("_")[1]
    print(quantity,unit)
    import datetime
    current_ts = datetime.datetime.now()
    #print(current_ts)
    if process_key.lower() == 'jde-gross_trade_sales_report-raw_load':
        if current_ts.strftime('%m') == '01':
            if unit.upper() == 'YEARS':
                v_start_range_fy=int(current_ts.strftime('%y'))-quantity
                v_end_range_fy=int(current_ts.strftime('%y'))
                v_start_range_month=1
                v_end_range_month=12
            elif unit.upper() == 'MONTHS':
                v_start_range_fy=int(current_ts.strftime('%y'))-1
                v_end_range_fy=int(current_ts.strftime('%y'))
                v_start_range_month=12-quantity+1
                v_end_range_month=int(current_ts.strftime('%m'))
            else:
                raise ValueError("get_incremental_fetch_variables:IF unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        else:
            if unit.upper() == 'YEARS':
                v_start_range_fy=int(current_ts.strftime('%y'))-quantity
                v_end_range_fy=int(current_ts.strftime('%y'))+1
                v_start_range_month=1
                v_end_range_month=12
            elif unit.upper() == 'MONTHS':
                v_start_range_fy=int(current_ts.strftime('%y'))
                v_end_range_fy=int(current_ts.strftime('%y'))+1
                v_start_range_month=int(current_ts.strftime('%m'))-quantity
                v_end_range_month=int(current_ts.strftime('%m'))
            else:
                raise ValueError("get_incremental_fetch_variables: ELSE unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        variables_dict={'v_start_range_fy': v_start_range_fy,'v_end_range_fy':v_end_range_fy ,'v_start_range_month':v_start_range_month,'v_end_range_month':v_end_range_month}
    elif process_key.lower() in ['modeln-pharmacy_report-raw_load','modeln-managed_care_report-raw_load','modeln-adjitem-raw_load','modeln-mco_report_build-rds_load']:
        if unit.upper() == 'YEARS':
            v_start_ADJITM_DT_START=datetime.date.today()-datetime.timedelta(quantity*12*30)
            v_end_ADJITM_DT_START=datetime.date.today()+datetime.timedelta(1)
        elif unit.upper() == 'MONTHS':
            v_start_ADJITM_DT_START=datetime.date.today()-datetime.timedelta(quantity*30)
            v_end_ADJITM_DT_START=datetime.date.today()+datetime.timedelta(1)
        else:
            raise ValueError("get_incremental_fetch_variables:1 unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        variables_dict={'v_start_ADJITM_DT_START':v_start_ADJITM_DT_START,'v_end_ADJITM_DT_START':v_end_ADJITM_DT_START}
    elif process_key.lower().startswith("citrix_bd_rep"):
        if unit.upper() == 'YEARS':
            v_start_DATE=datetime.date.today()-datetime.timedelta(quantity*12*30)
            v_start_YEAR=v_start_DATE.year
            v_start_MONTH=v_start_DATE.month
        elif unit.upper() == 'MONTHS':
            v_start_DATE=datetime.date.today()-datetime.timedelta(quantity*30)
            v_start_YEAR=v_start_DATE.year
            v_start_MONTH=v_start_DATE.month
        else:
            raise ValueError("get_incremental_fetch_variables:1 unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        variables_dict={'v_start_YEAR':v_start_YEAR,'v_start_MONTH':v_start_MONTH}
    else:
        raise ValueError("get_incremental_fetch_variables:else Block:Incremental logic is Not configured yet..for process_key={} !!".format(process_key))
    return variables_dict


###########################################################################################
#Dataframe save as csv file in s3 bucket location.
#param : df_csv
#param : bkt_name
#param : file_path
#return "SUCCESS"
############################################################################################     
def save_csv(df_csv, bkt_name, file_path):
    try:
        csv_buffer = StringIO()
        df_csv.to_csv(csv_buffer)
        s3.Object(bkt_name, file_path).put(Body=csv_buffer.getvalue())
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Message'] == 'NoSuchKey':
            print('No Such Object')
        else:
            print(e.response)
    return "SUCCESS"

###########################################################################################
#Prepare log information for raw ingestion .
#param : log_dynamo_dict
#return "SUCCESS"
############################################################################################  
def prepare_log_info_items(log_dynamo_dict,v_raw_ingest_errors,v_is_raw_ingested):
    
    end_timestamp = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
    
    try: v_id_key=log_dynamo_dict['id_key'] 
    except Exception: v_id_key=""
    
    try: v_raw_ingest_start_time=log_dynamo_dict['raw_ingest_start_time'] 
    except Exception: v_raw_ingest_start_time=""
    
    try: v_data_source=log_dynamo_dict['data_source'] 
    except Exception: v_data_source=""

    try: v_glue_ingest_job_id=log_dynamo_dict['glue_ingest_job_id'] 
    except Exception: v_glue_ingest_job_id=""
    
    try: v_glue_ingest_job_run_id=log_dynamo_dict['glue_ingest_job_run_id'] 
    except Exception: v_glue_ingest_job_run_id=""
    
    try: v_ingestion_subject=log_dynamo_dict['ingestion_subject'] 
    except Exception: v_ingestion_subject=""
    
    try: v_raw_file_name=log_dynamo_dict['raw_file_name'] 
    except Exception: v_raw_file_name=""
    
    try: v_bucket_name=log_dynamo_dict['bucket_name'] 
    except Exception: v_bucket_name=""
    
    try: v_target_s3_path=log_dynamo_dict['target_s3_path'] 
    except Exception: v_target_s3_path=""

    try: v_src_create_date=log_dynamo_dict['src_create_date'] 
    except Exception: v_src_create_date=""
    
    try: v_src_file_name=log_dynamo_dict['src_file_name'] 
    except Exception: v_src_file_name=""
    
    try: v_src_file_path=log_dynamo_dict['src_file_path'] 
    except Exception: v_src_file_path=""
    
    try: v_file_size=log_dynamo_dict['file_size'] 
    except Exception: v_file_size=""
    
    v_raw_folder_Name = "{}/{}".format(v_bucket_name,v_target_s3_path)
    #v_id_key = ""
    log_insert_dict={
     "ID-Key": v_id_key,
     "raw_ingest_start_time": v_raw_ingest_start_time,
     "data_source": v_data_source,
     "glue_ingest_job_id": v_glue_ingest_job_id,
     "glue_ingest_job_run_id": v_glue_ingest_job_run_id,
     "ingestion_subject": v_ingestion_subject,
     "src_Filesize": v_file_size, 
     "src_create_date": v_src_create_date,
     "src_file_name": v_src_file_name,
     "src_file_path": v_src_file_path, 
     "raw_folder_Name": v_raw_folder_Name,
     "raw_file_name": v_raw_file_name,
     "raw_data_count": "",
     "raw_ingest_end_time": end_timestamp,
     "raw_ingest_errors": v_raw_ingest_errors,
     "is_raw_ingested": v_is_raw_ingested,
     "glue_process_job_id": "",
     "glue_process_job_run_id": "", 
     "process_zone_qualitycheck": "",
     "process_file_name": "",
     "process_folder_name": "",
     "process_data_count": "",
     "process_start_time": "",
     "process_end_time":"", 
     "process_error": "",
     "is_process_ingested": "",
     "glue_rds_job_id": "",
     "glue_rds_job_run_id": "",
     "rds_data_count": "",
     "rds_start_time": "",
     "rds_end_time":"",
     "rds_error": "",
     "is_rds_ingested": ""
    }
    return log_insert_dict

###########################################################################################
#Insert file ingestion details in lfs-lh-gtn-execution-log dynamodb table.
#param : table_name
#param : item_dict
#return response_code
############################################################################################  
def insert_log_items_dynamo(table_name, log_item_dict): 
    error_code,error_msg='',''
    exec_log_tbl = control_dyn.Table(table_name)
    try:
        response = exec_log_tbl.put_item(Item=log_item_dict)
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
    print("error_code:{}-error_msg:{}".format(error_code,error_msg))   
    return error_code,error_msg
    
###########################################################################################
#Get ingestion details from lfs-lh-gtn-src-data-pipeline-config dynamodb table.
#param : table_name
#param : key_prefix
#return metadata 
############################################################################################    
def get_cetrix_config_items_dynamo(table_name, key_prefix):
    insert_log_table = control_dyn.Table(table_name)

    try:
        response = insert_log_table.scan(
            FilterExpression=Attr('ID-Key').begins_with(key_prefix)
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("From Initial Phase of Pagination response_code", response_code)
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

        data = response['Items']
        print("From Initial Phase of Pagination, Number of records:", len(data))

        while 'LastEvaluatedKey' in response:
            response = insert_log_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                          FilterExpression=Attr('ID-Key').begins_with(key_prefix)
                                          )

            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("From Loop Phase of Pagination response_code:", response_code)
            if response_code != 200:
                raise RuntimeError("scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200")

            print("Current Phase of Pagination, Number of records:", len(response['Items']))
            data.extend(response['Items'])

    except ClientError as e:
        print("Error inside get_process_ingest_file_list:", e)

    metadata = data
    print("Records:", metadata)
    print("Number of records:", len(metadata))
    return metadata, response_code

###########################################################################################
#Get src_file uploaded date from lfs-lh-gtn-execution-log dynamodb table, to validate 
#the current src_file uploaded date greater than privious uploaded date.
#param : table_name
#param : file_name
#param : file_path
#return sftp_file_upload_dt 
############################################################################################      
def get_sftp_file_last_dt(table_name, file_name, file_path, ingestion_subject):
    control_table = control_dyn.Table(table_name)

    try:
        response = control_table.scan(
            FilterExpression=Attr('src_file_name').eq(file_name) & Attr('src_file_path').eq(file_path) & Attr('ingestion_subject').eq(ingestion_subject),
            ProjectionExpression='src_create_date'
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("From Initial Phase of Pagination response_code:", response_code)
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

        data = response['Items']
        print("From Initial Phase of Pagination, Number of records:", len(data))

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

    sftp_file_upload_dt = data
    print("Records:", data)
    print("Number of records:", len(data))
    return sftp_file_upload_dt


def get_dynamo_process_log_entries(table_name,ingestion_subject):
    control_table = control_dyn.Table(table_name)

    try:
        response = control_table.scan(
            FilterExpression=Attr('ingestion_subject').eq(ingestion_subject),
            ProjectionExpression='src_create_date'
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("From Initial Phase of Pagination response_code", response_code)
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

        data = response['Items']
        print("From Initial Phase of Pagination, Number of records:", len(data))

        while 'LastEvaluatedKey' in response:
            response = control_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                          FilterExpression=Attr('ingestion_subject').eq(ingestion_subject),
                                          ProjectionExpression='src_create_date'
                                          )

            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("From Loop Phase of Pagination response_code:", response_code)
            if response_code != 200:
                raise RuntimeError("scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200")

            print("Current Phase of Pagination, Number of records:", len(response['Items']))
            data.extend(response['Items'])

    except ClientError as e:
        print("Error inside get_dynamo_process_log_entries:", e)

    records = data
    print("Records:", records)
    print("Number of records:", len(records))
    return records
    
###########################################################################################
#Get processed ingestion list from lfs-lh-gtn-execution-log dynamodb table.
#param : table_name
#return process_list 
############################################################################################
def get_process_ingest_file_list(table_name, source, ingestion_subject):
    control_table = control_dyn.Table(table_name)

    try:
        response = control_table.scan(
            FilterExpression=Attr('data_source').eq(source) & Attr('ingestion_subject').eq(ingestion_subject) & (Attr('is_process_ingested').eq('No') | Attr('is_process_ingested').eq(''))
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("From Initial Phase of Pagination response_code", response_code)
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

        data = response['Items']
        print("From Initial Phase of Pagination, Number of records:", len(data))

        while 'LastEvaluatedKey' in response:
            response = control_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                          FilterExpression=Attr('data_source').eq(source) & Attr('ingestion_subject').eq(ingestion_subject) & (Attr('is_process_ingested').eq('No') | Attr('is_process_ingested').eq(''))
                                          )

            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("From Loop Phase of Pagination response_code:", response_code)
            if response_code != 200:
                raise RuntimeError("scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200")

            print("Current Phase of Pagination, Number of records:", len(response['Items']))
            data.extend(response['Items'])

    except ClientError as e:
        print("Error inside get_process_ingest_file_list:", e)

    process_list = data
    print("Records:", process_list)
    print("Number of records:", len(process_list))
    return process_list

###########################################################################################
#Dataframe save as csv file in s3 bucket location.
#param : bucket_name
#param : key_path
#return bkt_flg,error_msg
############################################################################################ 
def s3_path_check(bkt_name,key_path):
    error_msg=''
    bkt_flg = False
    try:
        resp = client.head_object(Bucket=bkt_name,Key=key_path)
        bkt_flg = True
    except client.exceptions.ClientError as e:
        if e.response['Error']['Code'] == '404':
            error_msg = "FileNotFound Not Found in Bucket Name:{}-File Path:{} not ".format(bkt_name,key_path)
    return bkt_flg,error_msg
###########################################################################################
#Dataframe save as csv file in s3 bucket location.
#param : df_xl_op
#param : csv_bucket_name
#param : csv_name
#return "SUCCESS"
############################################################################################       
def save_as_without_index_csv(df_xl_op, csv_bucket_name, csv_name):
    flg = False
    error_msg = ''
    try:
        csv_buffer = StringIO()
        df_xl_op.to_csv(csv_buffer, index=False)
        s3.Object(csv_bucket_name, csv_name).put(Body=csv_buffer.getvalue())
        flg = True
    except botocore.exceptions.ClientError as e:
       if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(csv_bucket_name,str(e.response['Error']['Message']))
    return flg,error_msg
    
###########################################################################################
#Dataframe save as csv file in s3 bucket location.
#param : df_xl_op
#param : csv_bucket_name
#param : csv_name
#return "SUCCESS"
############################################################################################       
def save_as_csv(df_xl_op, csv_bucket_name, csv_name):
    flg = False
    error_msg = ''
    try:
        csv_buffer = StringIO()
        #df_xl_op.to_csv(csv_buffer)
        df_xl_op.to_csv(csv_buffer,index = None,header=True,quotechar='"')
        s3.Object(csv_bucket_name, csv_name).put(Body=csv_buffer.getvalue())
        flg = True
    except botocore.exceptions.ClientError as e:
       if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(csv_bucket_name,str(e.response['Error']['Message']))
    return flg,error_msg

###########################################################################################
#Update process ingestion list in lfs-lh-gtn-execution-log dynamodb table.
#param : table_name
#param : id_key
#param : raw_ingest_start_time
#param : process_item_dict
#return "Y" 
############################################################################################    
def update_process_log_items(table_name, id_key, raw_ingest_start_time, process_item_dict, process_zone_qualitycheck, process_error, is_process_ingest):
    error_code,error_msg='',''
    control_table = control_dyn.Table(table_name)
    try:
        end_timestamp = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        
        try: v_glue_process_job_id=process_item_dict['glue_process_job_id']
        except Exception: v_glue_process_job_id=""
    
        try: v_glue_process_job_run_id=process_item_dict['glue_process_job_run_id'] 
        except Exception: v_glue_process_job_run_id=""
    
        try: v_process_file_name=process_item_dict['process_file_name'] 
        except Exception: v_process_file_name=""
    
        try: v_process_folder_name=process_item_dict['process_folder_name'] 
        except Exception: v_process_folder_name=""
    
        try: v_process_start_time=process_item_dict['process_start_time'] 
        except Exception: v_process_start_time=""
        
    
        resp = control_table.update_item(
            Key={
                'ID-Key': id_key,
                'raw_ingest_start_time': raw_ingest_start_time
                },
                UpdateExpression='SET glue_process_job_id = :v_glue_process_job_id, glue_process_job_run_id = :v_glue_process_job_run_id, is_process_ingested = :is_process_ingest, process_end_time = :end_timestamp, process_error = :process_error, process_file_name = :v_process_file_name,process_folder_name = :v_process_folder_name, process_start_time = :v_process_start_time, process_zone_qualitycheck = :process_zone_qualitycheck',
                ExpressionAttributeValues={
                    ':v_glue_process_job_id': v_glue_process_job_id,
                    ':v_glue_process_job_run_id': v_glue_process_job_run_id,
                    ':is_process_ingest': is_process_ingest,
                    ':end_timestamp': end_timestamp,
                    ':process_error': process_error,
                    ':v_process_file_name': v_process_file_name,
                    ':v_process_folder_name': v_process_folder_name,
                    ':v_process_start_time': v_process_start_time,
                    ':process_zone_qualitycheck': process_zone_qualitycheck
                    }
                    )
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        
    return error_code,error_msg

###########################################################################################
#Email notification for Failure files send an email.
#param : msg_map
#param : msg_type
#param : topic_arn
#return email_notification 
############################################################################################        
def message_content1(failure_file_list):
    
    Subject = ""
    email_notification = "Failure"
    gen_expres = (str(file_name) for file_name in failure_file_list)
    separator = ', '
    file_names_str = separator.join(gen_expres)
    try:
        Subject = "Citrix Sftp: Map Break Down Reports -  Inconsistencies"
        msg_map = "Following Breakdown Report Files are inconsistent in the File format/schema :"+str(file_names_str)
        publishEmailNotification(json.dumps(msg_map), Subject, failure_arn_topic)
        email_notification = "Success"
    except Exception as e:
        print(e)
        print('Error getting for mail notification process')
        raise e
    return email_notification

###########################################################################################
#Validate the sorce file schema.
#param : pay_to_jde_schema_list
#param : pay_to_ora_schema_list
#param : jde_schema_list
#param : ora_schema_list
#param : xl_col_list
#return "Y/N"
############################################################################################  
#def schema_validation_flg(pay_to_jde_schema_list,pay_to_ora_schema_list,jde_schema_list,ora_schema_list,xl_col_list):
#    if pay_to_jde_schema_list == xl_col_list:
#        return "Y"
#    elif pay_to_ora_schema_list == xl_col_list:
#        return "Y"
#    elif jde_schema_list == xl_col_list:
#        return "Y"
#    elif ora_schema_list == xl_col_list:
#        return "Y"
#    else:
#        return "N"


def get_closest_matched_schema(expected_src_schema_list_of_sets,xl_col_list_set):
    closest_schema_dict={}
    closest_full_schema_dict={}
    cols_count=len(xl_col_list_set)
    print("cols_count=",cols_count)
    index_to_use=0
    counter=0
    for schema_set in expected_src_schema_list_of_sets:
        cols_missing=schema_set-xl_col_list_set
        print(len(cols_missing))
        closest_schema_dict[counter]=cols_missing
        closest_full_schema_dict[counter]=schema_set
        counter +=1
    
    for index,cols in closest_schema_dict.items():
        print(index,cols)
        cols_count_temp=len(cols)
        print("cols_count_temp=",cols_count_temp)
        if cols_count_temp < cols_count:
            cols_count,index_to_use=cols_count_temp,index
        
    print("Inside get_closest_matched_schema: FINAL index_to_use,cols_count:",index_to_use,cols_count)
    missing_columns_closest=closest_schema_dict[index_to_use]
    print("Inside get_closest_matched_schema: missing_columns_closest=",missing_columns_closest)
    closest_full_schema=closest_full_schema_dict[index_to_use]
    print("Inside get_closest_matched_schema: closest_full_schema=",closest_full_schema)
    
    return closest_full_schema,missing_columns_closest


def get_original_passed_schema(expected_src_schema_list,closest_full_schema):
    for original_schema in expected_src_schema_list:
        diff=set(original_schema)-closest_full_schema
        print("diff=",diff)
        if len(diff)==0:
            print("original_schema TO BE USED:",original_schema)
            return original_schema


def schema_validation_flg(expected_src_schema_list,xl_col_list,v_key_cols_from_schema):
    if xl_col_list in expected_src_schema_list:
        print("Schema Matched")
        return "Y",None,xl_col_list
    else:
        print("Schema Mismatch..!!, Will try to validate differently ")
        expected_src_schema_list_of_sets=[set(l) for l in expected_src_schema_list]
        xl_col_list_set=set(xl_col_list)
        if xl_col_list_set in expected_src_schema_list_of_sets:
            print("Columns Position might be a bit different, still OverAll Schema Matched..!!")
            original_schema=get_original_passed_schema(expected_src_schema_list,xl_col_list_set)
            return "Y",None,original_schema
        else:
            print("Really Missing some of the columns for sure..!! Now checking,whether the column Gaps can be filled in with NULLs or not")
            
            is_mandatory_columns_present_flag=is_mandatory_columns_present(xl_col_list,v_key_cols_from_schema)
            
            if is_mandatory_columns_present_flag is True:
                closest_full_schema,missing_columns_closest1=get_closest_matched_schema(expected_src_schema_list_of_sets,xl_col_list_set)
                print("closest_full_schema:",closest_full_schema)
                print("missing_columns_closest1:",missing_columns_closest1)
                
                if missing_columns_closest1 not in v_key_cols_from_schema:
                    print("Few non-important columns are missing, will note & apply NULL values to them for now..!!")
                    original_schema=get_original_passed_schema(expected_src_schema_list,closest_full_schema)
                    return "P",missing_columns_closest1,original_schema
                else :
                    print("Finally ,Schema Mismatched with different approach,as well..!!")
                    return "N",missing_columns_closest1,None
            else :
                print("Seems like mandatory_columns seems to be Absent !!")
                return "N",None,None

def is_mandatory_columns_present(xl_col_list,v_mandatory_columns_list):
    presence_counter=0
    for col in xl_col_list:
        if col in v_mandatory_columns_list:
            presence_counter+=1
    
    print("presence_counter=",presence_counter)
    
    if presence_counter == len(v_mandatory_columns_list):
        print("ALL MANDATORY Columns are present..!!")
        return True
    else:
        print("Mising few/all MANDATORY Columns !!")
        return False
    

##v_key_cols_from_schema=['c3','c21']
##
##xl_col_list=['c21','c1','c3']
##expected_src_schema_list=[['c1','c2','c3'],['c1','c20','c3'],['c1','c21','c3']]
##print("Schema Matched?:",schema_validation_flg(expected_src_schema_list,xl_col_list,v_key_cols_from_schema))
##
##xl_col_list=['c21','c10','c3']
##expected_src_schema_list=[['c1','c2','c3'],['c1','c20','c3'],['c1','c21','c3']]
##print("Schema Matched?:",schema_validation_flg(expected_src_schema_list,xl_col_list,v_key_cols_from_schema))


###########################################################################################
#Get gluejob run id.
#param :job_name
#return job_run_id
############################################################################################         
def get_glue_job_run_id(job_name):
    response = glue_client.get_job_runs(JobName = job_name)
    job_run_id = response["JobRuns"][0]["Id"]
    return job_run_id
    
def dynamo_db_table_valid_old(dynamo_db_list):
    dynamo_db_tbl_found = False
    tbl_name = ''
    dynamo_db_tbl_error = ''
    #tbl_resp = control_dyn.list_tables()
    tables = []
    for table in control_dyn.tables.all():
       tables.append(table.name)
    print(tables)
    for table_name in dynamo_db_list:
        print("table_name:{}".format(table_name))
        tbl_name = table_name
        if table_name in tables:
            dynamo_db_tbl_found = True
        else:
            dynamo_db_tbl_found = False
            dynamo_db_tbl_error = "Table {} does not exist in DynamoDB".format(tbl_name)
            break
            
    return dynamo_db_tbl_found,dynamo_db_tbl_error,tbl_name

def dynamo_db_table_valid(dynamo_db_list):
    dynamo_db_tbl_found = True
    tbl_name = 'NOT_VALIDATING_ANYMORE'
    dynamo_db_tbl_error = ''

    return dynamo_db_tbl_found,dynamo_db_tbl_error,tbl_name
    
    
def s3_path_dtls_valid(s3_path_list):
    s3_flg = False
    for s3_path_dtls in s3_path_list:
        s3_path_arr = s3_path_dtls.split('~')
        bucket_name = str(s3_path_arr[0])
        key_prefix = str(s3_path_arr[1])
        result = client.list_objects_v2(Bucket=bucket_name,Prefix=key_prefix)
        if 'Contents' in result:
            s3_flg = True
        else:
            s3_flg = False
        if s3_flg == False:
            break
    return s3_flg

def s3_path_dtls_valid_n_create(s3_path_list):
    s3_flg = False
    for s3_path_dtls in s3_path_list:
        s3_path_arr = s3_path_dtls.split('~')
        bucket_name = str(s3_path_arr[0])
        key_prefix = str(s3_path_arr[1])
        result = client.list_objects_v2(Bucket=bucket_name,Prefix=key_prefix)
        if 'Contents' in result:
            s3_flg = True
        else:
            print("Prefix is absent, may be initial Run.., hence creating it..!!")
            response = client.put_object(Bucket=bucket_name, Key=(key_prefix))
            response_code=response['ResponseMetadata']['HTTPStatusCode']
            if response_code == 200:
                print("Prefix got created successfully")
                s3_flg = True
            else:
                s3_flg = False
        if s3_flg == False:
            break
    return s3_flg

###########################################################################################
#Connect cetrix sftp and read files path, file names and retrus the files list as directory
#param : ftp_client
#param : file_path
#param : file_folder
#param : file_name
#return sftp_file_path
############################################################################################
def sftp_relay_files_dtls(ftp_client, file_path, file_folder, file_name, ingest_folder_list):
    print("file_path:{}-file_folder:{}-file_name:{}".format(file_path,file_folder,file_name))
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst()
    print("sftp_flie_path:{}".format(sftp_flie_path))
    year = str(datetime.now().year)
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for folder_name in sftp_flie_path:
        if folder_name in ingest_folder_list:
            ftp_client.cwd(file_path+folder_name+"/")
            sub_flie_path = ftp_client.nlst()
            print("sub_flie_path=====>{}".format(sub_flie_path))
            for file_name in sub_flie_path:
                sftp_full_path = "{}{}/,{}".format(file_path,folder_name,file_name)
                inc += 1
                sftp_file_path[folder_name+"~"+str(inc)] = sftp_full_path
    return sftp_file_path
    
###########################################################################################
#Connect cetrix sftp and read files path, file names and retrus the files list as directory
#param : ftp_client
#param : file_path
#return sftp_file_path
############################################################################################      
def sftp_essbase_files_dtls(ftp_client, file_path):
    print("file_path:{}".format(file_path))
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst()
    print("sftp_flie_path:{}".format(sftp_flie_path))
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for folder_name in sftp_flie_path:
        ftp_client.cwd(file_path+folder_name+"/")
        sub_flie_path = ftp_client.nlst()
        print("sub_flie_path=====>{}".format(sub_flie_path))
        for file_name in sub_flie_path:
            sftp_full_path = "{}{}/,{}".format(file_path,folder_name,file_name)
            inc += 1
            sftp_file_path[folder_name+"~"+str(inc)] = sftp_full_path
    return sftp_file_path
    
###########################################################################################
#Connect cetrix sftp and read files path, file names and retrus the files list as directory
#param : ftp_client
#param : file_path
#return sftp_file_path
############################################################################################      
def sftp_integrichain_files_dtls(ftp_client, file_path):
    print("file_path:{}".format(file_path))
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst()
    print("sftp_flie_path:{}".format(sftp_flie_path))
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for file_name in sftp_flie_path:
        sftp_full_path = "{},{}".format(file_path,file_name)
        inc += 1
        folder_name = file_name.split('.')[0]
        sftp_file_path[folder_name+"~"+str(inc)] = sftp_full_path
    return sftp_file_path

###########################################################################################
#Email notification for Errors.
#param : msg_map
#param : msg_type
#param : topic_arn
#return email_notification 
############################################################################################        
def message_content(log_dynamodb_items_dict,error_msg,layer_type,v_env):
    info_type='FAILURE'
    success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern,v_env,v_app)
    print("message_content: SNS Topics in use are:",success_arn_topic, failure_arn_topic)
    
    try:
        if layer_type == 'RAW':
            job_name = log_dynamodb_items_dict['glue_ingest_job_id']
        elif layer_type == 'PROCESS':
            job_name = log_dynamodb_items_dict['glue_process_job_id']
        elif layer_type == 'RDS':
            job_name = log_dynamodb_items_dict['glue_rds_job_id']
        else:
            job_name = 'UNKNOWN'
        
        if 'WARNING' in error_msg.upper():
            info_type='WARNING'
        
        Subject,msg_map = email_msg_content(log_dynamodb_items_dict,job_name,layer_type,error_msg,v_env,info_type)
        publishEmailNotification(json.dumps(msg_map, indent=4), Subject, failure_arn_topic)
        email_notification = "Success"
    except Exception as e:
        print(e)
        print('Error getting for mail notification process')
        raise e
    return email_notification

###########################################################################################
#Publish email notification based on targetArn.
#param : msg
#param : sub
#param : targetArn
#return response
############################################################################################ 
def publishEmailNotification(msg, sub, targetArn):
    response = sns_client.publish(
        TargetArn=targetArn,
        Message=msg,
        Subject=sub
    )
    return response
    
def email_msg_content(log_dynamodb_items_dict,glue_job_id,layer_type,error_msg,v_env,info_type='FAILURE'):
    subject = ""
    msg_body = ""
    if layer_type == 'RAW' or layer_type =='PRE-VALID':
        subject = "{} ,ENV:{} ,Raw Ingestion: {}".format(info_type,v_env,glue_job_id)
    elif layer_type == 'PROCESS' or layer_type =='PRE-VALID':
        subject = "{} ,ENV:{} ,Process Execution: {}".format(info_type,v_env,glue_job_id)
    elif layer_type == 'RDS' or layer_type =='PRE-VALID':
        subject = "{} ,ENV:{} ,RDS Execution: {}".format(info_type,v_env,glue_job_id)
    else:
        subject = "{} ,ENV:{} ,Process Ingestion: {}".format(info_type,v_env,glue_job_id)
        
    msg_body = email_msg_body(layer_type, log_dynamodb_items_dict, error_msg,v_env)    
    return subject,msg_body
    
def email_msg_body(layer_type, log_dynamodb_items_dict,error_msg,v_env):
    msg = ''
    if layer_type == 'RAW' and len(log_dynamodb_items_dict) > 0 :
        key_id,glue_ingest_job_run_id,src_file_name,table_name=log_dynamodb_items_dict['id_key'],log_dynamodb_items_dict['glue_ingest_job_run_id'],log_dynamodb_items_dict['src_file_name'],log_dynamodb_items_dict['table_name']
        msg = {
        'ENV': v_env,
        'Dynamo DB Table Name': table_name,
        'ID-Key': key_id,
        'glue_ingest_job_run_id': glue_ingest_job_run_id,
        'src_file_name': src_file_name,
        'error_msg': error_msg
        }
    elif layer_type == 'PROCESS' and len(log_dynamodb_items_dict) > 0 :
        key_id,glue_process_job_run_id,process_file_name,ingest_errors,table_name,expected_schema,src_schema,src_file_name=log_dynamodb_items_dict['id_key'],log_dynamodb_items_dict['glue_process_job_run_id'],log_dynamodb_items_dict['process_file_name'],error_msg,log_dynamodb_items_dict['table_name'],log_dynamodb_items_dict['expected_schema'],log_dynamodb_items_dict['src_schema'],log_dynamodb_items_dict['src_file_name']
        msg = {
        'ENV': v_env,
        'Dynamo DB Table Name': table_name,
        'ID-Key': key_id,
        'glue_process_job_run_id': glue_process_job_run_id,
        'process_file_name': process_file_name,
        'error_msg': error_msg,
        'src_file_name': src_file_name,
        'Expected_Schema': expected_schema,
        'Incoming_Schema': src_schema
        }
    elif layer_type == 'RDS' and len(log_dynamodb_items_dict) > 0 :
        print("to be coded")
        #key_id,glue_process_job_run_id,process_file_name,ingest_errors,table_name,expected_schema,src_schema,src_file_name=log_dynamodb_items_dict['id_key'],log_dynamodb_items_dict['glue_process_job_run_id'],log_dynamodb_items_dict['process_file_name'],error_msg,log_dynamodb_items_dict['table_name'],log_dynamodb_items_dict['expected_schema'],log_dynamodb_items_dict['src_schema'],log_dynamodb_items_dict['src_file_name']
        #msg = {
        #'ENV': v_env,
        #'Dynamo DB Table Name': table_name,
        #'ID-Key': key_id,
        #'glue_process_job_run_id': glue_process_job_run_id,
        #'process_file_name': process_file_name,
        #'error_msg': error_msg,
        #'src_file_name': src_file_name,
        #'Expected_Schema': expected_schema,
        #'Incoming_Schema': src_schema
        #}
    elif len(log_dynamodb_items_dict) > 0 :
        glue_process_job_run_id = log_dynamodb_items_dict['glue_process_job_run_id']
        msg = {
        'ENV': v_env,
        'glue_job_run_id': glue_process_job_run_id,
        'error_msg': error_msg 
        }
    
    return msg

def sort_dates(dates_list):
    def date_key(date_string):
        return datetime.strptime(date_string, '%Y-%m-%d %H:%M:%S')
    return sorted(dates_list, key=date_key)
    
###########################################################################################
#Connect cetrix sftp and read files path, file names and retrus the files list as directory
#param : ftp_client
#param : file_path
#param : file_folder
#param : file_name
#return sftp_file_path
############################################################################################      
def sftp_budget_files_dtls(ftp_client, file_path):
    print("file_path:{}".format(file_path))
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst()
    print("sftp_flie_path:{}".format(sftp_flie_path))
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for file_name in sftp_flie_path:
        sftp_full_path = "{},{}".format(file_path,file_name)
        inc += 1
        sftp_file_path[file_name+"~"+str(inc)] = sftp_full_path
    return sftp_file_path
    
                