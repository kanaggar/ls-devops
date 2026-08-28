import sys
import ftplib
import ssl
from io import BytesIO
import io
import boto3,botocore
from datetime import datetime
import yaml
from dateutil import parser
import time
import pytz
from pytz import timezone
import os
import sftp_citrix_common
from dataclasses import dataclass
import json
from io import StringIO
from boto3.dynamodb.conditions import Key, Attr
from botocore.exceptions import ClientError

import sftp_citrix_common

v_env='nonprod'
secret_name = f"lfs-{v_env}-citrix-sftp"

secretsmanagerclient = boto3.client('secretsmanager')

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


#####################################################################################
#Establish cetrix sftp connection using secretsmanagerclient
#return ftp_client
#####################################################################################
def get_sftp_client_conn():
    sftp_conn_dtls = get_sftp_conn_dtls(secret_name)
    ftp_client = sftp_citrix_common.ImplicitFTP_TLS()
    #ftp_client = ImplicitFTP_TLS()
    ftp_client.connect(host=sftp_conn_dtls.get('sftp_citrix_host'), port=int(sftp_conn_dtls.get('sftp_citrix_port')))
    ftp_client.login(user=sftp_conn_dtls.get('sftp_citrix_username'), passwd=sftp_conn_dtls.get('sftp_citrix_password'))
    ftp_client.prot_p()
    return ftp_client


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
            ftp_client.cwd(file_path+folder_name+"/")
            sub_flie_path = [folder3 for folder3 in ftp_client.nlst() if (v_current_YEAR == v_start_YEAR and int(folder3.split(".")[0]) >= v_start_MONTH) or v_current_YEAR > v_start_YEAR ]
            print("sub_flie_path=====>",sub_flie_path)
            for sub_fld in sub_flie_path:
                print("Starting for sub_fld: ",sub_fld)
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
    print("Returning Final sftp_file_path:",sftp_file_path)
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
    elif process_key.lower().startswith("citrix_bd_rep_"):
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

#v_filename = str(get_item['filename'])
#v_source_location = str(get_item['source_location'])+"/"
#v_source = str(get_item['source'])
#file_name_arr = v_filename.split(" ")
#v_file_name_prefix = str(file_name_arr[0])
#v_ingestion_subject = str(get_item['ingestion_subject'])

v_source_location="/LFS_Contract_Administration/MAP Monthly Reporting/"
v_filename="Breakdown Reports"
file_name_arr = v_filename.split(" ")
v_file_name_prefix = str(file_name_arr[0])

process_key="citrix_bd_rep_1002"
incremental_fetch_expr="4_MONTHS"
response=get_incremental_fetch_variables(process_key,incremental_fetch_expr)

v_start_YEAR=response["v_start_YEAR"]
v_start_MONTH=response["v_start_MONTH"]
print(v_start_YEAR,v_start_MONTH)

################Get all files information fetching from sftp server#######################
ftp_client = get_sftp_client_conn()
sftp_file_path = sftp_files_dtls_map_breakdown(ftp_client, v_source_location, v_filename, v_file_name_prefix,v_start_YEAR,v_start_MONTH)

for v in sftp_file_path.values():
  print(v)