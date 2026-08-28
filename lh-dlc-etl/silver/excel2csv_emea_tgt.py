####################################
# Convert Excel sheet docs to CSV
####################################

import logging
import sys

from awsglue.utils import getResolvedOptions

import datetime
import csv
import pandas as pd
import utility_modules
import ast
from csv import QUOTE_ALL
from sys import argv
from configparser import ConfigParser
from os import listdir, remove
from os.path import join
from shutil import rmtree
from datetime import date,timedelta
from argparse import ArgumentParser, RawTextHelpFormatter
import numpy as np
from pandas import read_excel, Series, concat, date_range,offsets,to_numeric
from boto3 import resource, client
import warnings
warnings.filterwarnings('ignore')

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)



def rename_file(old_filename):
  import os
  new_filename, _ = os.path.splitext(old_filename)
  new_filename += ".csv"
  return new_filename

def extract_before_so(filename):
  import re
  pattern = r"(?:^|_)([A-Z]{2})(?=_SO)"
  match = re.search(pattern, filename)

  return match.group(1) if match else None

def excel2csv_processing(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))

    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

    current_ts = datetime.datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day

    v_process_start_time = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted = {v_process_start_time}".format(v_process_start_time=v_process_start_time))

    ######################################################################################################
    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))

    config_record = config_records[0]

    app_name = config_record["app_name"]
    logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

    job_run_id = utility_modules.get_glue_job_run_id(job_id)
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

    v_data_source = config_record["source"]
    v_ingestion_subject = config_record["ingestion_subject"]
    #v_output_file_name = config_record.get('output_file_name', 'output.csv')
    v_zone = config_record["processing_zone"]
    #v_c_flag=config_record['c_flag']
    v_starting_zone = v_zone

    if v_starting_zone.lower() == 'rds_start':
        v_end_zone = 'rds_end'
    elif v_starting_zone.lower() == 'process_start':
        v_end_zone = 'process_end'
    else:
        v_end_zone = v_zone

    v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    v_output_s3_folder = config_record['output_folder']
    v_process = config_record["RDS_pickup_location"]
    #v_cols = ast.literal_eval(config_record["cols"])


    v_wf_name = config_record["wf_name"].format(ENV=ENV)

    v_error = ""
    v_layer_type = "PROCESS"
    process_update_items = {'id_key': v_config_key,
                            'glue_process_job_id': job_id,
                            'glue_process_job_run_id': job_run_id,
                            'app_name': app_name,
                            'process_folder_name': 'NA',
                            'process_file_name': 'NA',
                            'src_file_name': 'NA',
                            'wf_name': v_wf_name
                            }

    logger.info("{app_name}: Master Job starting for config-Key: {v_config_key} ".format(app_name=app_name,v_config_key=v_config_key))
    logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name, v_args=args))

    v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
    logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,v_key_val_pattern=v_key_val_pattern))

    response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name,response_code=response_code))

    fetched_records_count = len(records)
    logger.info("{app_name}: Number of config records fetched = {fetched_records_count}".format(app_name=app_name,fetched_records_count=fetched_records_count))



    if fetched_records_count > 0:
        # need to pick up the latest record
        for iterate in range(fetched_records_count):
            response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
            latest_record = records[0] # by default 1st record
            v_output_file_name_src=latest_record['raw_file_name']
            v_output_file_name=rename_file(v_output_file_name_src)


            logger.info("{app_name}: Job will continue for record {record}: ".format(app_name=app_name, record=latest_record))

            # create output file path
            v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
            v_final_s3_folder = "{}{}".format(v_output_s3_folder, v_dynamic_s3_folder)
            v_output_path = "{}/{}".format(v_base_s3_output_path, v_final_s3_folder)
            logger.info("{app_name}: Output file will be written to: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))

            process_update_items['process_folder_name'] = v_output_path

            # get source file to read
            v_raw_file_name, file_to_read = get_file_to_read(app_name, latest_record)

            v_output_file_encoding = config_record['output_file_encoding']
            v_csv_separator = config_record['csv_separator']

            final_df_row_count = 0
            if file_to_read is None:
                logger.info("{app_name}: Job will not continue as source file path not available. Check process log entry record={record}".format(app_name=app_name, record=latest_record))
                raise ValueError("Job will not continue as source file path not available. Check process log entry record={record}".format(record=latest_record))
            else:
                logger.info("{app_name}: Source data would be read from: {file_to_read}".format(app_name=app_name, file_to_read=file_to_read))
                try:
                    logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                    process_update_items['src_file_name'] = file_to_read
                    v_output_file = v_output_path + v_output_file_name

                     #File Manipulation & Processing
                    #for file in listdir(self.input_path):
                    if 'SP' in file_to_read:
                        #Spain
                        print('Spain')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','trade_tender','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        #JDE Sell-IN Tenders [jde_strips_cy]
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_strips_cy'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2
                        A['month'] = [i.strftime('%Y-%m-%d') for i in \
                                     date_range(f'{year}-01-01',f'{int(year)+1}-01-01',\
                                     freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'SPAIN'
                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Actual Calls to Pharmacies
                        df1 = df.loc[:,'c_act_phcy_jan':'c_act_phcy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pharmacy_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2
                        # Strip Volume Category
                        df1 = df.loc[:,'vol_cat_act_jan':'vol_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat'] = df2
                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2
                        # CR1 MS 
                        df1 = df.loc[:,'vol_ms__jan':'vol_ms__dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['vol_ms_cr1'] = df2
                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # Strip Volume Share (Trade) / Strip Volume (Tender) Attainment
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2
                        SP = A[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1',\
                        'ms_tgt_ytd','jde_strips_cy','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat',\
                        'cum_tot_strp_vol_ytd','no_terr','vol_ms_cr1','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        sp_col=['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1',\
                        'ms_tgt_ytd','jde_strips_cy','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat',\
                        'cum_tot_strp_vol_ytd','no_terr','vol_ms_cr1','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(sp_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[sp_col]=SP[sp_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                        
                    elif 'PT' in file_to_read:
                        #Portugal
                        print('Portugal')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2
                        A['month'] = [i.strftime('%Y-%m-%d') for i in \
                                      date_range(f'{year}-01-01',f'{int(year)+1}-01-01', freq='1M')\
                                      -offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'PORTUGAL'

                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Actual Calls to Pharmacies
                        df1 = df.loc[:,'c_act_phcy_jan':'c_act_phcy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pharmacy_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2
                        # Strip Volume Category
                        df1 = df.loc[:,'vol_cat_act_jan':'vol_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat'] = df2
                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2
                        # YTD MS LFS Actuals
                        df1 = df.loc[:,'ms_act_ytd_cur_mnth'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_act_ytd_cur_mnth'] = df2
                        # YTD Category Performace
                        df1 = df.loc[:,'ytd_cat_per_vs_ly'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ytd_cat_per_vs_ly'] = df2
                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # MS/ Strip Volume Attainment
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2

                        PT = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1',\
                        'ms_tgt_ytd','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','cum_tot_strp_vol_ytd',\
                        'ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        pt_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1',\
                        'ms_tgt_ytd','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','cum_tot_strp_vol_ytd',\
                        'ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(pt_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[pt_col]=PT[pt_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                        
                    
                    elif 'DE' in file_to_read:
                        # Germany
                        print('Germany')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #MOH Strips Actual Current Year
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_actl_moh'] = df2
                        #MOH Strips Target Current Year
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt_moh'] = df2
                        #Target - Monthly strip volume (IQVIA) [strip_vol_tgt]
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #Target - Monthly strip volume (IQVIA + MOH) [strip_vol_tgt_iqvia_moh]
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt_iqvia_moh'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2

                        A['month'] = [i.strftime('%Y-%m-%d') for i in \
                        date_range(f'{year}-01-01',f'{int(year)+1}-01-01', freq='1M')\
                        -offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'GERMANY'

                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Actual Calls to Pharmacies
                        df1 = df.loc[:,'c_act_phcy_jan':'c_act_phcy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pharmacy_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals IQVIA only
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl_iqvia'] = df2
                        # Strip Volume Category IQVIA only
                        df1 = df.loc[:,'vol_cat_act_jan':'vol_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat_iqvia'] = df2
                        # Cumulative total strip volume YTD Actuals IQVIA + MOH
                        df1 = df.loc[:,'vol_rtl_lfs_act_jan':'vol_rtl_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd_iqvia_moh'] = df2
                        # CR1 total strip volume Actuals IQVIA + MOH
                        df1 = df.loc[:,'vol_rtl_cat_act_jan':'vol_rtl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cr1_tot_strp_vol_actl_iqvia_moh'] = df2
                        # Cumulative total strip volume YTD Actuals IQVIA only
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd_actl_iqvia'] = df2
                        # YTD MS LFS Actuals
                        df1 = df.loc[:,'ms_act_ytd_cur_mnth'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_act_ytd_cur_mnth'] = df2
                        # YTD Category Performace
                        df1 = df.loc[:,'ytd_cat_per_vs_ly'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ytd_cat_per_vs_ly'] = df2
                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # Strip Sales MS Attainment (Based on LFS Strips MS)
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2
                        # MOH Strips Actual 2022
                        df1 = df.loc[:,'moh_actual_strips_jan':'moh_actual_strips_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_actl_moh'] = df2
                        # Cummulative MOH Strips Actual 2022 YTD
                        df1 = df.loc[:,'moh_actual_strips ytd_jan':'moh_actual_strips ytd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_strp_actl_moh'] = df2

                        DE = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl_moh',\
                        'strip_vol_tgt_moh','strip_vol_tgt','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls',\
                        'calls_to_targeted','calls_to_hp','remote_calls','hcp_calls','pharmacy_calls',\
                        'mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh',\
                        'cum_tot_strp_vol_ytd_actl_iqvia','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly',\
                        'no_terr','actl_coaching','actl_phy_coaching','strp_vol_attmt','pitcher_calls',\
                        'pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'strp_actl_moh','cum_strp_actl_moh',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        de_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl_moh',\
                        'strip_vol_tgt_moh','strip_vol_tgt','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls',\
                        'calls_to_targeted','calls_to_hp','remote_calls','hcp_calls','pharmacy_calls',\
                        'mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh',\
                        'cum_tot_strp_vol_ytd_actl_iqvia','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly',\
                        'no_terr','actl_coaching','actl_phy_coaching','strp_vol_attmt','pitcher_calls',\
                        'pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'strp_actl_moh','cum_strp_actl_moh',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(de_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[de_col]=DE[de_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                       
                
                    elif 'IT' in file_to_read:
                        # Italy
                        print('Italy')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','iqvia_vol','ex_factory_volume','hp_tgt','fy_tgt_hp_freq',\
                        'ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp'
                        ]]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        #ACTUALS - Ex Factory Volume
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ex_factory_vol_actl'] = df2
                        #Target - Ex Factory Volume
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ex_factory_vol_tgt'] = df2
                        #Target Meters - RBM for Meter Effeciency
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_eff_tgt'] = df2
                        #Target Strips - RBM for Meter Effeciency
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_eff_tgt'] = df2
                        #Meter Shipped Actuals (eaches)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.11':f'{year}-12-01 00:00:00.11'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_ship_actl'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.12':f'{year}-12-01 00:00:00.12'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2

                        A['month'] = [i.strftime('%Y-%m-%d') for i in date_range(f'{year}-01-01',\
                        f'{int(year)+1}-01-01', freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'ITALY'

                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Actual Calls to Pharmacies
                        df1 = df.loc[:,'c_act_phcy_jan':'c_act_phcy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pharmacy_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2
                        # Strip Volume Category
                        df1 = df.loc[:,'vol_cat_act_jan':'vol_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat'] = df2
                        # Strip Volme for Meter Efficiency Actual
                        df1 = df.loc[:,'vol_rtl_cat_act_jan':'vol_rtl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_mtr_eff_actl'] = df2
                        # Meter Volume LFS Actuals for ME
                        df1 = df.loc[:,'met_lfs_act_jan':'met_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_mtr_eff_actl'] = df2
                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2
                        # YTD MS LFS Actuals
                        df1 = df.loc[:,'ms_act_ytd_cur_mnth'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_act_ytd_cur_mnth'] = df2
                        # YTD Category Performace
                        df1 = df.loc[:,'ytd_cat_per_vs_ly'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ytd_cat_per_vs_ly'] = df2

                        # IQVIA LFS Volume for MS
                        df1 = df.iloc[:,354:365].T
                        df2 = Series(df1.values.ravel('F'))
                        A['iqvia_lfs_vol_ms'] = df2
                        # IQVIA Category Volume for MS
                        df1 = df.iloc[:,366:377].T
                        df2 = Series(df1.values.ravel('F'))
                        A['iqvia_cat_vol_ms'] = df2

                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # Strip Sales Volume Attainment YTD
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2
                        # Ex Factory Sales Actuals
                        df1 = df.loc[:,'jde_sellin_ph_strips_cy_jan':'jde_sellin_ph_strips_cy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ex_factory_sales_actl'] = df2

                        IT = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','ex_factory_vol_actl',\
                        'ex_factory_vol_tgt','mtr_eff_tgt','strip_eff_tgt','iqvia_vol','ex_factory_volume',\
                        'mtr_ship_actl','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy',\
                        'ttl_calls','calls_to_targeted','calls_to_hp','remote_calls','hcp_calls',\
                        'pharmacy_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl',\
                        'mtr_vol_mtr_eff_actl','cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly',\
                        'no_terr','iqvia_lfs_vol_ms','iqvia_cat_vol_ms','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg',\
                        'p3_msg','other_msg','ex_factory_sales_actl',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        it_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','ex_factory_vol_actl',\
                        'ex_factory_vol_tgt','mtr_eff_tgt','strip_eff_tgt','iqvia_vol','ex_factory_volume',\
                        'mtr_ship_actl','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy',\
                        'ttl_calls','calls_to_targeted','calls_to_hp','remote_calls','hcp_calls',\
                        'pharmacy_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl',\
                        'mtr_vol_mtr_eff_actl','cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly',\
                        'no_terr','iqvia_lfs_vol_ms','iqvia_cat_vol_ms','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg',\
                        'p3_msg','other_msg','ex_factory_sales_actl',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(it_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[it_col]=IT[it_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                   
                    elif 'FR' in file_to_read:
                        # France
                        print('France')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                'ytd_ms_tgt_fy','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        print('code ran till A concat')
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        #JDE Sellin for direct sales to Pharmacies Strips for 2022
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_strips_cy'] = df2
                        #JDE Sellin for direct sales to Pharmacies Strips for 2021
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_strips_py'] = df2
                        #JDE Sellin for direct sales to Pharmacies Meters for 2022
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_meters_cy'] = df2
                        #JDE Sellin for direct sales to Pharmacies Meters for 2021
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_meters_py'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.11':f'{year}-12-01 00:00:00.11'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2

                        A['month'] = [i.strftime('%Y-%m-%d') for i in date_range(f'{year}-01-01',\
                        f'{int(year)+1}-01-01', freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'FRANCE'
                        print('code ran till after block 2')
                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Actual Calls to Pharmacies
                        df1 = df.loc[:,'c_act_phcy_jan':'c_act_phcy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pharmacy_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2
                        # Strip Volume Category
                        df1 = df.loc[:,'vol_cat_act_jan':'vol_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat'] = df2
                        # Retail Strip Volume LFS
                        df1 = df.loc[:,'vol_rtl_lfs_act_jan':'vol_rtl_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_retail'] = df2
                        # Hopital Strip Volume LFS
                        df1 = df.loc[:,'vol_hpl_lfs_act_jan':'vol_hpl_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_hosp'] = df2
                        # Retail Strip Volume Category
                        df1 = df.loc[:,'vol_rtl_cat_act_jan':'vol_rtl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat_retail'] = df2
                        # Hopital Strip Volume Category
                        df1 = df.loc[:,'vol_hpl_cat_act_jan':'vol_hpl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat_hosp'] = df2
                        # Meter Volume LFS Actuals
                        df1 = df.loc[:,'met_lfs_act_jan':'met_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_actl'] = df2
                        # Meter Volume Category Actuals
                        df1 = df.loc[:,'met_cat_act_jan':'met_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_cat_actl'] = df2
                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2
                        # YTD MS LFS Actuals
                        df1 = df.loc[:,'ms_act_ytd_cur_mnth'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_act_ytd_cur_mnth'] = df2
                        # YTD Category Performace
                        df1 = df.loc[:,'ytd_cat_per_vs_ly'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ytd_cat_per_vs_ly'] = df2
                        # Hospital CR1 MS Trend (R12 months)
                        df1 = df.iloc[:,388:399].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cr1_ms_hosp'] = df2
                        # Retail CR1 MS Trend (R12 months)
                        df1 = df.iloc[:,400:411].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cr1_ms_retail'] = df2
                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # Strip Sales Volume Attainment YTD
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2
                        # JDE Sell in Strips (Direct Pharmacies) 2022
                        df1 = df.loc[:,'jde_sellin_ph_strips_cy_jan':'jde_sellin_ph_strips_cy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_sellin_ph_strips_cy'] = df2
                        # JDE Sell in Strips (Direct Pharmacies) 2021
                        df1 = df.loc[:,'jde_sellin_ph_strips_ly_jan':'jde_sellin_ph_strips_ly_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_sellin_ph_strips_ly'] = df2
                        # JDE Sell in Meters (Direct Pharmacies) 2022
                        df1 = df.loc[:,'jde_sellin_ph_meters_cy_jan':'jde_sellin_ph_meters_cy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_sellin_ph_mtr_cy'] = df2
                        # JDE Sell in Meters (Direct Pharmacies) 2021
                        df1 = df.loc[:,'jde_sellin_ph_meters_ly_jan':'jde_sellin_ph_meters_ly_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['jde_sellin_ph_mtr_ly'] = df2
                        FR = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','ttl_calls','calls_to_targeted','calls_to_hp','remote_calls',\
                        'hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','strp_vol_retail','strp_vol_hosp',\
                        'strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','cr1_ms_hosp',\
                        'cr1_ms_retail','actl_coaching','actl_phy_coaching','strp_vol_attmt','pitcher_calls',\
                        'pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly','jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        fr_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','ttl_calls','calls_to_targeted','calls_to_hp','remote_calls',\
                        'hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','strp_vol_retail','strp_vol_hosp',\
                        'strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','cr1_ms_hosp',\
                        'cr1_ms_retail','actl_coaching','actl_phy_coaching','strp_vol_attmt','pitcher_calls',\
                        'pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg',\
                        'jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly','jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly',\
                        'ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(fr_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[fr_col]=FR[fr_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name

                    elif 'UKI' in file_to_read:
                        # UKI
                        print('UKI')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        #Strips Shipped Targets / K (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_tgt_k_cr1'] = df2
                        #Meters Shipped Targets (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_tgt_cr1'] = df2
                        #Strips per Meter target (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_mtr_tgt_cr1'] = df2
                        #Strips Shipped Actuals / K (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_actl_k_cr1'] = df2
                        #Meters Shipped Actuals (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.11':f'{year}-12-01 00:00:00.11'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_actl_cr1'] = df2
                        #Strips per Meter Actual (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.12':f'{year}-12-01 00:00:00.12'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_per_meter_actl_cr1'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.13':f'{year}-12-01 00:00:00.13'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2
                        A['month'] = [i.strftime('%Y-%m-%d') for i in date_range(f'{year}-01-01',\
                        f'{int(year)+1}-01-01', freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'UKI'

                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Actual Calls to Pharmacies
                        df1 = df.loc[:,'c_act_phcy_jan':'c_act_phcy_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pharmacy_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2
                        # Strip Volume Category
                        df1 = df.loc[:,'vol_cat_act_jan':'vol_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat'] = df2
                        # Retail Strip Volume Category
                        df1 = df.loc[:,'vol_rtl_cat_act_jan':'vol_rtl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat_retail'] = df2
                        # Hopital Strip Volume Category
                        df1 = df.loc[:,'vol_hpl_cat_act_jan':'vol_hpl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat_hosp'] = df2
                        # Meter Volume LFS Actuals
                        df1 = df.loc[:,'met_lfs_act_jan':'met_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_actl'] = df2
                        # Meter Volume Category Actuals
                        df1 = df.loc[:,'met_cat_act_jan':'met_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_cat_actl'] = df2
                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2
                        # YTD MS LFS Actuals
                        df1 = df.loc[:,'ms_act_ytd_cur_mnth'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_act_ytd_cur_mnth'] = df2
                        # YTD Category Performace
                        df1 = df.loc[:,'ytd_cat_per_vs_ly'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ytd_cat_per_vs_ly'] = df2

                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # Strip Sales Volume Attainment YTD
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2
                        # UKI METERS SHIPPED CY actuals
                        df1 = df.loc[:,'meters_shipped_act_jan':'meters_shipped_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['uki_mtr_shipped_cy_actl'] = df2
                        # UKI STRIPS SHIPPED / K CY actuals
                        df1 = df.loc[:,'strips_shipped_act_jan':'strips_shipped_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['uki_strp_shipped_cy_actl'] = df2

                        UKI = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1',\
                        'ms_tgt_ytd','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','ttl_calls','calls_to_targeted','calls_to_hp','remote_calls',\
                        'hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','strp_vol_cat_retail',\
                        'strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl','cum_tot_strp_vol_ytd',\
                        'ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','uki_mtr_shipped_cy_actl','uki_strp_shipped_cy_actl']]
                        uki_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1',\
                        'ms_tgt_ytd','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','ttl_calls','calls_to_targeted','calls_to_hp','remote_calls',\
                        'hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','strp_vol_cat','strp_vol_cat_retail',\
                        'strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl','cum_tot_strp_vol_ytd',\
                        'ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','uki_mtr_shipped_cy_actl','uki_strp_shipped_cy_actl']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(uki_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[uki_col]=UKI[uki_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                
                    elif 'RU' in file_to_read:
                        # Russia
                        print('Russia')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','fy_gold','fy_silver','fy_bronze']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        #Total sellout Value Target
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_sellout_tgt'] = df2
                        #Total sellout Value actuals
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_sellout_actl'] = df2
                        #LFS Strip volume actuals CR1
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['lfs_strip_vol_actl_cr1'] = df2
                        #Strip Volume Category CR1
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_ctgry_cr1'] = df2
                        #Meter Volume LFS Actuals
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.11':f'{year}-12-01 00:00:00.11'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_actl'] = df2
                        #Meter Volume Category Actuals
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.12':f'{year}-12-01 00:00:00.12'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_vol_ctgry_actl'] = df2
                        #Tender CR1 MS Trend (R12 months)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.13':f'{year}-12-01 00:00:00.13'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['tender_cr1_ms_r12'] = df2
                        #Retail CR1 MS Trend (R12 months)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.14':f'{year}-12-01 00:00:00.14'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['rtl_cr1_ms_r12'] = df2
                        #Reflect meter sellout volume actuals
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.15':f'{year}-12-01 00:00:00.15'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_sellout_vol_actl'] = df2
                        #Reflect meter sellout volume targets
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.16':f'{year}-12-01 00:00:00.16'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_sellout_vol_tgt'] = df2
                        #Retail channel performance value actuals CR1
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.17':f'{year}-12-01 00:00:00.17'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['rtl_actl_cr1'] = df2
                        #Retail channel performance value targets CR1
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.18':f'{year}-12-01 00:00:00.18'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['rtl_tgt_cr1'] = df2
                        #Tender channel performance value actuals CR1
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.19':f'{year}-12-01 00:00:00.19'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['tender_actl_cr1'] = df2
                        #Tender channel performance value targets CR1
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.20':f'{year}-12-01 00:00:00.20'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['tender_tgt_cr1'] = df2
                        #Working Days in Field Target
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.21':f'{year}-12-01 00:00:00.21'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['wrk_day_tgt'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.22':f'{year}-12-01 00:00:00.22'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2

                        A['month'] = [i.strftime('%Y-%m-%d') for i in date_range(f'{year}-01-01',\
                        f'{int(year)+1}-01-01', freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'RUSSIA'
                        RU = A[['month','country','region','territory','rep_id','rep_name',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1',\
                        'tender_tgt_cr1','wrk_day_tgt','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','fy_gold','fy_silver','fy_bronze','no_terr']]
                        ru_col=['month','country','region','territory','rep_id','rep_name',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1',\
                        'tender_tgt_cr1','wrk_day_tgt','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','fy_gold','fy_silver','fy_bronze','no_terr']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(ru_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[ru_col]=RU[ru_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                       
            
                    elif 'AT' in file_to_read:
                        # Austria
                        print('Austria')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #TARGET - MONTHLY STRIP VOLUME
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #Actuals - Monthly strip volume
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_actl'] = df2
                        #Strips Shipped Targets / K (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_tgt_k_cr1'] = df2
                        #Meters Shipped Targets (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_tgt_cr1'] = df2
                        #Strips per Meter target (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_mtr_tgt_cr1'] = df2
                        #Strips Shipped Actuals / K (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_actl_k_cr1'] = df2
                        #Meters Shipped Actuals (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_actl_cr1'] = df2
                        #Strips per Meter Actual (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.11':f'{year}-12-01 00:00:00.11'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_per_meter_actl_cr1'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.12':f'{year}-12-01 00:00:00.12'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2

                        A['month'] = [i.strftime('%Y-%m-%d') for i in date_range(f'{year}-01-01',\
                        f'{int(year)+1}-01-01', freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'AUSTRIA'

                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2

                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2

                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2

                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2

                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # MS/ Strip Volume Attainment
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2
                        AT = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','strip_vol_actl',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','ttl_calls','calls_to_targeted','calls_to_hp','remote_calls',\
                        'hcp_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','cum_tot_strp_vol_ytd','no_terr',\
                        'actl_coaching','actl_phy_coaching','strp_vol_attmt','pitcher_calls',\
                        'pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg']]
                        at_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','strip_vol_actl',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy','ttl_calls','calls_to_targeted','calls_to_hp','remote_calls',\
                        'hcp_calls','mtr_placed_actl','days_in_field_actl','contacted_hp_customers',\
                        'cumulative_calls_to_hp','strp_vol_actl','cum_tot_strp_vol_ytd','no_terr',\
                        'actl_coaching','actl_phy_coaching','strp_vol_attmt','pitcher_calls',\
                        'pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(at_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[at_col]=AT[at_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                    
                    
                    elif 'BE' in file_to_read:
                        # Belgium
                        print('Belgium')
                        year = v_raw_file_name.split('.')[0][-4:]
                        df = read_excel(file_to_read,header=1)
                        df.columns = df.columns.astype(str).str.strip().str.lower()
                        A = concat([df[['region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','tgt_strip_ytd','tgt_meter_ytd',\
                        'tgt_ratio_ytd','hp_tgt','fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth',\
                        'ytd_ms_tgt_fy']]]*12).sort_index().reset_index().drop('index',axis=1)
                        #ACTIVE REP FLAG
                        df1 = df.loc[:,f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actv_rep_flag'] = df2
                        #TOTAL TARGET CALL
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_tgt_calls'] = df2
                        #TARGET - DAYS IN FIELD
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_tgt'] = df2
                        #TARGET - METERS ALLOCATED
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_allocated_tgt'] = df2
                        #Target - Monthly strip volume (Hospital Channel ex factory)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_tgt'] = df2
                        #Actuals - Monthly strip volume (Hospital Channel ex factory)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_vol_actl'] = df2
                        #TARGET - MONTHLY MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.6':f'{year}-12-01 00:00:00.6'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_cr1'] = df2
                        #TARGET - YTD MARKET SHARE
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.7':f'{year}-12-01 00:00:00.7'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_tgt_ytd'] = df2
                        #Strips Shipped Targets / K (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.8':f'{year}-12-01 00:00:00.8'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_tgt_k_cr1'] = df2
                        #Meters Shipped Targets (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.9':f'{year}-12-01 00:00:00.9'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_tgt_cr1'] = df2
                        #Strips per Meter target (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.10':f'{year}-12-01 00:00:00.10'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_mtr_tgt_cr1'] = df2
                        #Strips Shipped Actuals / K (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.11':f'{year}-12-01 00:00:00.11'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_actl_k_cr1'] = df2
                        #Meters Shipped Actuals (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.12':f'{year}-12-01 00:00:00.12'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_actl_cr1'] = df2
                        #Strips per Meter Actual (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.13':f'{year}-12-01 00:00:00.13'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strip_per_meter_actl_cr1'] = df2
                        #FOC Meters Shipped to Customers (JDE) (CR1)
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.14':f'{year}-12-01 00:00:00.14'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['foc_mtr_jde_cr1'] = df2
                        # No of territories
                        df1 = df.loc[:,f'{year}-01-01 00:00:00.15':f'{year}-12-01 00:00:00.15'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['no_terr'] = df2

                        A['month'] = [i.strftime('%Y-%m-%d') for i in date_range(f'{year}-01-01',\
                        f'{int(year)+1}-01-01', freq='1M')-offsets.MonthBegin(1)]*(int(len(A)/12))
                        A['country'] = 'BELGIUM'

                        # Below code added as part of v2:
                        # Total Actual Calls
                        df1 = df.loc[:,'c_act_ttl_jan':'c_act_ttl_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ttl_calls'] = df2
                        # Actual Calls to Targeted Customers
                        df1 = df.loc[:,'c_act_tgt_jan':'c_act_tgt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_targeted'] = df2
                        # Actual Calls to HPs
                        df1 = df.loc[:,'c_act_hp_jan':'c_act_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['calls_to_hp'] = df2
                        # Remote calls
                        df1 = df.loc[:,'c_act_rmt_jan':'c_act_rmt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['remote_calls'] = df2
                        # Actual Calls to HCPs
                        df1 = df.loc[:,'c_act_hcp_jan':'c_act_hcp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['hcp_calls'] = df2
                        # Meters Placed (Actual)
                        df1 = df.loc[:,'m_act_jan':'m_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['mtr_placed_actl'] = df2
                        # Actual Days in Field
                        df1 = df.loc[:,'dif_act_jan':'dif_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['days_in_field_actl'] = df2
                        # Number of HP customers contacted
                        df1 = df.loc[:,'hp_cntd_jan':'hp_cntd_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['contacted_hp_customers'] = df2
                        # Cumulative Total HP calls
                        df1 = df.loc[:,'cum_c_hp_jan':'cum_c_hp_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cumulative_calls_to_hp'] = df2
                        # Strip Volume LFS Actuals
                        df1 = df.loc[:,'vol_lfs_act_jan':'vol_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_actl'] = df2
                        # Retail Strip Volume LFS
                        df1 = df.loc[:,'vol_rtl_lfs_act_jan':'vol_rtl_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_retail'] = df2
                        # Hopital Strip Volume LFS
                        df1 = df.loc[:,'vol_hpl_lfs_act_jan':'vol_hpl_lfs_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_hosp'] = df2
                        # Retail Strip Volume Category
                        df1 = df.loc[:,'vol_rtl_cat_act_jan':'vol_rtl_cat_act_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_cat_retail'] = df2
                        # Cumulative total strip volume YTD
                        df1 = df.loc[:,'cum_ttl_str_jan':'cum_ttl_str_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cum_tot_strp_vol_ytd'] = df2
                        # YTD MS LFS Actuals
                        df1 = df.loc[:,'ms_act_ytd_cur_mnth'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ms_act_ytd_cur_mnth'] = df2
                        # YTD Category Performace
                        df1 = df.loc[:,'ytd_cat_per_vs_ly'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['ytd_cat_per_vs_ly'] = df2
                        # Retail CR1 MS Trend (R12 months)
                        df1 = df.iloc[:,376:387].T
                        df2 = Series(df1.values.ravel('F'))
                        A['cr1_ms_retail'] = df2
                        # Actual #Coachings
                        df1 = df.loc[:,'coach_jan':'coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_coaching'] = df2
                        # Actual #Physical Coachings
                        df1 = df.loc[:,'phy_coach_jan':'phy_coach_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['actl_phy_coaching'] = df2
                        # MS/ Strip Volume Attainment
                        df1 = df.loc[:,'sales_att_jan':'sales_att_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['strp_vol_attmt'] = df2
                        # Pitcher calls
                        df1 = df.loc[:,'pit_call_jan':'pit_call_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls'] = df2
                        # Pitcher calls with mkt material
                        df1 = df.loc[:,'pit_call_mkt_jan':'pit_call_mkt_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['pitcher_calls_with_mkt_material'] = df2
                        # Calls with P1 msg
                        df1 = df.loc[:,'calls_p1_jan':'calls_p1_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p1_msg'] = df2
                        # Calls with P2 msg
                        df1 = df.loc[:,'calls_p2_jan':'calls_p2_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p2_msg'] = df2
                        # Calls with P3 msg
                        df1 = df.loc[:,'calls_p3_jan':'calls_p3_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['p3_msg'] = df2
                        # Calls with Other msg
                        df1 = df.loc[:,'calls_other_jan':'calls_other_dec'].T
                        df2 = Series(df1.values.ravel('F'))
                        A['other_msg'] = df2

                        BE = A[['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','strip_vol_actl',\
                        'ms_tgt_cr1','ms_tgt_ytd','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd',\
                        'strip_tgt_k_cr1','mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1',\
                        'mtr_actl_cr1','strip_per_meter_actl_cr1','foc_mtr_jde_cr1','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls',\
                        'calls_to_targeted','calls_to_hp','remote_calls','hcp_calls','mtr_placed_actl',\
                        'days_in_field_actl','contacted_hp_customers','cumulative_calls_to_hp',\
                        'strp_vol_actl','strp_vol_retail','strp_vol_hosp','strp_vol_cat_retail',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr',\
                        'cr1_ms_retail','actl_coaching','actl_phy_coaching','strp_vol_attmt',\
                        'pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg']]
                        be_col=['month','country','region','territory','rep_id','rep_name','level',\
                        'calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','strip_vol_actl',\
                        'ms_tgt_cr1','ms_tgt_ytd','tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd',\
                        'strip_tgt_k_cr1','mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1',\
                        'mtr_actl_cr1','strip_per_meter_actl_cr1','foc_mtr_jde_cr1','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls',\
                        'calls_to_targeted','calls_to_hp','remote_calls','hcp_calls','mtr_placed_actl',\
                        'days_in_field_actl','contacted_hp_customers','cumulative_calls_to_hp',\
                        'strp_vol_actl','strp_vol_retail','strp_vol_hosp','strp_vol_cat_retail',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr',\
                        'cr1_ms_retail','actl_coaching','actl_phy_coaching','strp_vol_attmt',\
                        'pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg','other_msg']
                        col = ['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']
                        rem_col=list(set(col)-set(be_col))
                        df_col=pd.DataFrame(columns=rem_col)
                        df_col[be_col]=BE[be_col]
                        cols = list(df_col.select_dtypes(object).columns)
                        cat_cols = ['month', 'country', 'region', 'territory', 'rep_id', 'rep_name','trade_tender', 'level']
                        clean = [i for i in cols if i not in cat_cols]
                        df_col[clean] = df_col[clean].apply(to_numeric, errors='coerce')
                        df_col.replace(np.nan,0,inplace=True)
                        df_col = df_col[['month','country','region','territory','rep_id','rep_name','trade_tender',\
                        'level','calls_per_day_tgt','remote_calls_tgt','actv_rep_flag','ttl_tgt_calls',\
                        'days_in_field_tgt','mtr_allocated_tgt','strip_vol_tgt','ms_tgt_cr1','ms_tgt_ytd',\
                        'tgt_strip_ytd','tgt_meter_ytd','tgt_ratio_ytd','strip_vol_actl','strip_tgt_k_cr1',\
                        'mtr_tgt_cr1','strip_mtr_tgt_cr1','strip_actl_k_cr1','mtr_actl_cr1',\
                        'strip_per_meter_actl_cr1','foc_mtr_jde_cr1','jde_strips_cy','jde_strips_py',\
                        'jde_meters_cy','jde_meters_py','ex_factory_vol_actl','ex_factory_vol_tgt','mtr_eff_tgt',\
                        'strip_eff_tgt','iqvia_vol','ex_factory_volume','mtr_ship_actl','ttl_sellout_tgt',\
                        'ttl_sellout_actl','lfs_strip_vol_actl_cr1','strip_vol_ctgry_cr1','mtr_vol_actl',\
                        'mtr_vol_ctgry_actl','tender_cr1_ms_r12','rtl_cr1_ms_r12','mtr_sellout_vol_actl',\
                        'mtr_sellout_vol_tgt','rtl_actl_cr1','rtl_tgt_cr1','tender_actl_cr1','tender_tgt_cr1',\
                        'wrk_day_tgt','strip_vol_actl_moh','strip_vol_tgt_moh','strip_vol_tgt_iqvia_moh','hp_tgt',\
                        'fy_tgt_hp_freq','ytd_ms_tgt_cur_mnth','ytd_ms_tgt_fy','ttl_calls','calls_to_targeted',\
                        'calls_to_hp','remote_calls','hcp_calls','pharmacy_calls','mtr_placed_actl','days_in_field_actl',\
                        'contacted_hp_customers','cumulative_calls_to_hp','strp_vol_actl_iqvia','strp_vol_cat_iqvia',\
                        'cum_tot_strp_vol_ytd_iqvia_moh','cr1_tot_strp_vol_actl_iqvia_moh','cum_tot_strp_vol_ytd_actl_iqvia',\
                        'strp_vol_actl','strp_vol_cat','strp_vol_mtr_eff_actl','mtr_vol_mtr_eff_actl','strp_vol_retail',\
                        'strp_vol_hosp','strp_vol_cat_retail','strp_vol_cat_hosp','mtr_vol_actl','mtr_vol_cat_actl',\
                        'cum_tot_strp_vol_ytd','ms_act_ytd_cur_mnth','ytd_cat_per_vs_ly','no_terr','iqvia_lfs_vol_ms',\
                        'iqvia_cat_vol_ms','vol_ms_cr1','cr1_ms_hosp','cr1_ms_retail','actl_coaching','actl_phy_coaching',\
                        'strp_vol_attmt','pitcher_calls','pitcher_calls_with_mkt_material','p1_msg','p2_msg','p3_msg',\
                        'other_msg','strp_actl_moh','cum_strp_actl_moh','jde_sellin_ph_strips_cy','jde_sellin_ph_strips_ly',\
                        'jde_sellin_ph_mtr_cy','jde_sellin_ph_mtr_ly','ex_factory_sales_actl','uki_mtr_shipped_cy_actl',\
                        'uki_strp_shipped_cy_actl','fy_gold','fy_silver','fy_bronze','ttl_plannd_calls','ttl_call_capacity','%_calls_to_targeted','%calls_to_hp','%calls_to_ph','%calls_to_hcp']]
                        gt_targets = df_col.sort_values(['country','region','territory','rep_id','rep_name'])
                        gt_targets.to_csv(v_output_file,index=False, sep='|', quoting=QUOTE_ALL)
                        process_update_items['process_file_name'] = v_output_file_name
                        
                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    final_df_row_count = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}, error={e}".format(app_name=app_name, v_error=v_error, e=e))

            if len(v_error) > 500:
                try:
                    logger.error("{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(app_name=app_name, e=e))
                    v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
                except Exception as e1:
                    logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
                    try:
                        v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
                    except Exception as e2:
                        logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e2))
                        v_error_short = v_error[:500]
            else:
                v_error_short = v_error

            v_process_folder_name = v_output_file
            v_process_data_count = final_df_row_count

            record = latest_record
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'raw_folder_name': record['raw_folder_name'],
                                'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                                'process_file_name': v_output_file_name,
                                'process_data_count': v_process_data_count, 'process_start_time': v_process_start_time}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if v_error != "":
                utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
    else:
        ##Sending Warning notification
        v_error = "Warning:Input file not found for processing"
        utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)

    logger.info("{app_name}: Job completed for config-Key:{v_config_key}".format(app_name=app_name,v_config_key=v_config_key))


def get_file_to_read(app_name, record):
    v_raw_folder_name = record["raw_folder_name"]
    if v_raw_folder_name == '':
        logger.info("{app_name}: Job will not continue as source folder is not specified. Check raw_folder_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source folder is not available. Check raw_folder_name in process log entry")

    v_raw_file_name = record['raw_file_name']
    if v_raw_file_name == '':
        logger.info("{app_name}: Job will not continue as source file name is not specified. Check raw_file_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source file name is not available. Check raw_file_name in process log entry")

    if not v_raw_folder_name.startswith('s3://'):
        v_raw_folder_name = 's3://' + v_raw_folder_name

    file_to_read = "{}{}".format(v_raw_folder_name, v_raw_file_name)
    logger.info("{app_name}: source folder to read :{v_raw_folder_name}".format(app_name=app_name, v_raw_folder_name=v_raw_folder_name))

    print('v_raw_file_name:', v_raw_file_name,'file_to_read:', file_to_read)
    return v_raw_file_name,file_to_read
    

