import csv
import logging


from datetime import datetime
from datetime import date
from csv import reader
from io import StringIO, BytesIO
from os import path
from zipfile import ZipFile
from boto3 import client
from boto3 import resource
from pandas import read_excel
import boto3
import pandas as pd
from pyxlsb import open_workbook as open_xlsb
#from CommonUtils 
import UtilityConstants_canada

v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), datetime.today().strftime("%d")
# coding=utf8
def get_s3_connection():
    """
       Purpose : This function creates a S3 client connection and returns the connection
    """
    try:
        logging.info("Creating S3 connection")
        s3 = client('s3')
        return s3
    except Exception as err:
        logging.error("S3 connection could not be established" + str(err))


def get_s3_resource():
    """
        Purpose : This function creates a S3 resource connection and returns the connection
    """
    try:
        logging.info("Creating S3 connection")
        s3 = resource('s3')
        return s3
    except Exception as err:
        logging.error("S3 connection could not be established" + str(err))


def check_file_extension(key, bucket_name, extension):
    """
           Purpose : This function will check the file extension
           :param key: Complete path of the file i.e. file_path + file_name
           :param bucket_name: S3 bucket name
           :param extension: file extension
           :return:
    """
    return_status = dict()
    extension_match = False
    return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
    return_status[UtilityConstants_canada.RESULT_KEY] = extension_match
    #print("check_file_extension - Key: "+key)
    print("check_file_extension - bucket_name: " + bucket_name)
    print("check_file_extension - extension: " + extension)

    try:
        logging.info("Connecting to S3bucket:")
        s3 = get_s3_connection()
        #print("Prefix", key)
        for list_object in s3.list_objects_v2(Bucket=bucket_name, Prefix=key, Delimiter='/')['Contents']:
            file_key = list_object['Key']
            #print("file_key: ", file_key)
            final_key = file_key.split('/')[-1]
            #print("Final Key", final_key)
            #print("Extension: ", path.splitext(final_key)[1].lower())
            if file_key.startswith(key) and path.splitext(final_key)[1].lower() == '.' + extension.lower():
                extension_match = True
                return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
                return_status[UtilityConstants_canada.RESULT_KEY] = extension_match
                break

        return return_status
    except Exception as err:
        errstr = "Something went wrong while checking file extension: " + str(err)
        logging.error(errstr)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = errstr
        return return_status


def excel_to_csv(key, bucket, skip_n_row, file_delimiter, per_cols, dt_cols, dt_format ,frmt_int,frmt_float,set_decimal_place):
    """
           Purpose : This function converts xlsx to csv and uploads the file to staging layer
           :param key: Complete path of the file i.e. file_path + file_name + extension
           :param bucket: S3 bucket name
           :param skip_n_row: Number of rows to be skipped from the excel file
           :param file_delimiter: Expected delimiter of the csv file
           :return:
    """
    return_status = dict()
    try:
        logging.info("Converting xls or xlsx to csv:")
        print("Converting xls or xlsx to csv")
        s3 = get_s3_connection()
        #print(key)
        obj = s3.get_object(Bucket=bucket, Key=key)
        data = obj['Body'].read()
        print("Per Cols: "+per_cols)
        print("Dt Cols: " + dt_cols)
        print("Dt Cols: " + dt_format)
        print("Format to integer, column name: "+frmt_int)
        print("Format to float, column name: " + frmt_float)
        print("Set the place after decimal pointer for float type only : " + set_decimal_place)




        df = read_excel(BytesIO(data), keep_default_na=False, dtype=str,skiprows =skip_n_row)

        #df = read_excel(BytesIO(data),keep_default_na=False,dtype=str,engine='pyxlsb')
        #df = read_excel(BytesIO(data), keep_default_na=False, dtype=str, converters={'Share Growth':lambda value: '{:.1f}%'.format(value * 100),'Volume Growth':lambda value: '{:.1f}%'.format(value * 100)})
        #print(df["Share Growth"])
        #if get_Per_Colmns != '':
        def format_float(num):
            return ('%i' if num == int(num) else '%s') % num



        if per_cols !='':
            col=per_cols.split(",")
            #print("Printing Columns")
            for i in col:
                i=int(i)
                col_name=df.columns[i]
                #print("Col_Name for Percentage Conversion : "+ col_name)
                #df[i] = round(df[i].astype(float)*100,1).astype(str)+"%"

                df[col_name] = round(df[col_name].astype(float)*100,1)
                df[col_name]=df[col_name].apply(format_float).astype(str)+"%"
                #print(df[col_name])
                #print(df.columns)
        if dt_cols !='':
            col = dt_cols.split(",")
            for i in col:
                i = int(i)
                col_name = df.columns[i]
                #print("Col_Name for date format change Conversion : " + col_name)

                if dt_format !='':
                    dt_format=str(dt_format).strip().replace("'", "")
                    #print("dt_format: "+dt_format)

                    #print(pd.to_datetime(df[i]).dt.strftime(dt_format))
                    df[col_name] = pd.to_datetime(df[col_name]).dt.strftime(dt_format)

        if frmt_int !='':
            col=frmt_int.split(",")
            for i in col:
                i=int(i)

                col_name=df.columns[i]

                #print("Column Name for Integer Conversion: "+col_name)
                try:
                    #df[col_name] = pd.to_numeric(df[col_name], errors='coerce')
                    #df[col_name] = df[col_name].round(set_decimal_place).astype(str).replace('nan').astype(float).astype(int)

                    df[col_name] = df[col_name].astype(float).astype(int)
                    df[col_name] = df[col_name].apply(format_float).astype(str)
                    #print(df[col_name])
                except:
                    df[col_name]=df[col_name]
        if frmt_float !='':
            col=frmt_float.split(",")
            for i in col:
                i=int(i)
                col_name=df.columns[i]

                #print("Float conversion Column Name: "+col_name)
                if set_decimal_place !='':
                    set_decimal_place=int(set_decimal_place)
                    try:
                        df[col_name]=pd.to_numeric(df[col_name], errors='coerce')
                        df[col_name]=df[col_name].round(set_decimal_place).astype(str).replace('nan','')

                        #df[col_name]=round(df[col_name].astype(float),set_decimal_place)
                        #df[col_name]=df[col_name].apply(format_float).astype(str)
                        #print(df[col_name])
                    except:
                        df[col_name]=df[col_name]


        csv_buffer = StringIO()
        if file_delimiter.lower() == 'tab':
            file_delimiter='\t'

        df.to_csv(csv_buffer, header=True, index=False, encoding='utf-8', sep=file_delimiter, float_format=str,
                  quotechar='"', escapechar=file_delimiter)
        #print(csv_buffer.getvalue())

        csv_buffer.seek(0)
        v_path = path.splitext(key)[0]
        tgt_path = v_path + ".csv"
        print("Data Parsed through excel to csv method")
        s3.put_object(Bucket=bucket, Body=csv_buffer.getvalue(), Key=tgt_path)
        print("File converted to csv returning from function.")
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "File Converted to CSV"
        return return_status
    except Exception as err:
        errstr = "Something went wrong while converting xlsx/xls to CSV" + str(err)
        logging.error(errstr)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = errstr
        return return_status


def file_copy_utility(key, bucket, bucket2copy, tgt_path):
    """
           Purpose : This function moves the file from one location to another.
           :param key: Complete path of the file i.e. file_path + file_name + extension
           :param bucket: S3 bucket name
           :param tgt_path: Target location path where file has to be moved
           :return:
    """
    return_status = dict()
    s3 = get_s3_resource()
    msg = "Moving the file :" + str(key) + "to" + str(tgt_path)
    logging.info(msg)
    try:
        copy_source = {
            'Bucket': bucket,
            'Key': key
        }
        file_nm = key.split('/')[-1]
        v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        final_path = tgt_path + v_dynamic_s3_folder  + file_nm 
        logging.info("Moving File to" + final_path)
        #s3.meta.client.copy(copy_source, bucket, final_path)
        #print("File Copied through file_copy_utility - key: "+key)
        #print("File Copied through file_copy_utility - file_nm: " + file_nm)
        #print("File Copied through file_copy_utility - final_path: " + final_path)
        print("File Copied through file_copy_utility - bucket: " + bucket)
        obj = s3.Object(bucket, key)
        file_extnsion = path.splitext(key)[1].lower()
        print("FIle Extension :"+file_extnsion)
        if file_extnsion in ('.csv','.txt'):
            contents = obj.get()['Body'].read().decode(encoding="utf-8", errors="ignore")
            #print("Preparing Copy, Data: "+str(contents))
            client = boto3.client('s3')
            client.put_object(Body=str(contents), Bucket=bucket2copy, Key= final_path)
        else:
            s3.meta.client.copy(copy_source, bucket2copy, final_path)
        print("File Copied through file_copy_utility")
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "File Copy Successful"
        return return_status , final_path, file_nm
    except Exception as err:
        errstr = "Something went wrong while moving file to" + tgt_path + str(err)
        logging.error(errstr)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = errstr
        return return_status , final_path, file_nm


def delete_file(key, bucket):
    return_status = dict()
    logging.info("Deleting the file from Landing Area")
    s3 = get_s3_resource()
    try:
        s3.Object(bucket, key).delete()
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "File Deleted Successfully"
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while deleting the file" + str(err)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = errmsg
        return return_status


def unzip_file_utility(key, bucket):
    """
    Purpose : This function unzips the zipped files and returns S3 key for all the files.
    :param key: Complete path of the file i.e. file_path + file_name
    :param bucket: S3 bucket name
    :return:
    """
    return_status = dict()
    final_path = list()
    s3_resource = get_s3_resource()
    try:
        msg = "Starting Unzip process for " + key
        logging.info(msg)
        zip_obj = s3_resource.Object(bucket_name=bucket, key=key)
        buffer = BytesIO(zip_obj.get()["Body"].read())
        z = ZipFile(buffer)
        landing_path = path.splitext(key)[0]

        iterator = 0
        for filename in z.namelist():
            v_path = str(landing_path) + "/" + filename
            final_path.insert(iterator, v_path)
            iterator += 1
            logging.info(v_path)
            s3_resource.meta.client.upload_fileobj(
                z.open(filename),
                Bucket=bucket,
                Key=v_path
            )
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = final_path
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while Unzipping the file" + str(err)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = errmsg
        return return_status


def get_file_key(file_pattern, bucket_name):
    """
       Purpose : This function search for file name and returns list of Keys having match
       :param file_pattern: File pattern to be searched in Landing area
       :param bucket_name: S3 bucket name
       :return:
    """
    return_status = dict()
    key_list = []
    s3 = get_s3_connection()
    try:
        # coding=utf8
        msg = "Retrieving file key corresponding to file pattern: " + file_pattern
        logging.info(msg)
        iterator = 0
        for file_key in s3.list_objects_v2(Bucket=bucket_name, Prefix=file_pattern, Delimiter='/')['Contents']:
            key_list.insert(iterator, file_key['Key'])
            iterator += 1
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = key_list
        logging.info("File Keys Retrieved successfully :" + str(key_list))
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while retrieving file keys" + str(err)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = key_list
        return return_status


def get_object_data_metadata(bucket_name):

    return_status = dict()
    file_attribute = dict()
    result_list = []
    s3 = get_s3_resource()

    try:
        logging.info("Reading configs from object_data_metadata file")
        obj = s3.Object(bucket_name, UtilityConstants_canada.OBJECT_DATA_METADATA)
        iterator = -1
        contents = obj.get()['Body'].read().decode(encoding="utf-8", errors="ignore")
        line1 = contents.splitlines()
        for line in reader(line1, skipinitialspace=True, delimiter=','):
            if iterator == -1:
                iterator += 1
                continue
            else:
                file_attribute[UtilityConstants_canada.FILE_PATTERN] = line[0]
                file_attribute[UtilityConstants_canada.FILE_EXTENSION] = line[1]
                file_attribute[UtilityConstants_canada.FILE_ARCHIVE_PATH] = line[2]
                file_attribute[UtilityConstants_canada.FIE_STAGE_PATH] = line[3]
                file_attribute[UtilityConstants_canada.FILE_REJECT_PATH] = line[4]
                file_attribute[UtilityConstants_canada.FILE_DELIMITER] = str(line[5])
                file_attribute[UtilityConstants_canada.FILE_COLUMN_CNT] = line[6]
                file_attribute[UtilityConstants_canada.SKIP_ROWS] = line[7]
                file_attribute[UtilityConstants_canada.EXTENSION_CHECK_FLG] = line[8]
                file_attribute[UtilityConstants_canada.COLUMN_CHECK_FLG] = line[9]
                file_attribute[UtilityConstants_canada.ACTIVE_FLG] = line[10]
                file_attribute[UtilityConstants_canada.NAME_PERCENTAGE_FIELDS] = line[11]
                file_attribute[UtilityConstants_canada.NAME_DATE_FIELDS] = line[12]
                file_attribute[UtilityConstants_canada.DATE_FIELDS_FORMAT] = line[13]
                file_attribute[UtilityConstants_canada.FORMAT_TO_INT] = line[14]
                file_attribute[UtilityConstants_canada.FORMAT_TO_FLOAT] = line[15]
                file_attribute[UtilityConstants_canada.SET_DECIMAL_PLACE_FOR_FLOAT_TYPE] = line[16]


                result_list.insert(iterator, file_attribute.copy())
                iterator += 1
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = result_list
        logging.info("Config File read complete ....")
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while reading File Metadata" + str(err)
        sys.exit(1)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = result_list
        return return_status


def check_number_of_columns(key, bucket, delimiter, column_cnt, skip_rows):
    """
       Purpose : This code counts number of columns in a file.
       :param key: Complete path of the file i.e. file_path + file_name + extension
       :param bucket: S3 bucket name
       :param delimiter: Delimiter of the file
       :param column_cnt: Number of columns expected in the files.
       :return:
        """
    return_status = dict()
    s3 = get_s3_resource()
    if skip_rows != 0:
        #print(skip_rows)
        skip_rows = skip_rows - 1
    #print("Reading Number of Columns in the file" + key)
    try:
        logging.info("Reading Number of Columns in the file" + key)
        obj = s3.Object(bucket, key)
        # coding=utf8
        line = obj.get()['Body'].read().decode(encoding="utf-8", errors="ignore")
        first_line = line.splitlines()[skip_rows]
        logging.info("Headers in the file: " + first_line)
        logging.info("Type of the file: " + str(type(first_line)))

        if delimiter.lower() == 'tab':
            length = len(first_line.split('\t'))
        else:
            length = len(first_line.split(delimiter))
        logging.info("Number of columns in the file: " + str(length))
        logging.info("Number of columns expected in the file: " + str(column_cnt))
        logging.info("Delimiter: " + str(delimiter))
        logging.info("Delimiter DataType : " + str(type(delimiter)))
        print("Number of columns in the file: " + str(length))
        print("Number of columns expected in the file: " + str(column_cnt))
        print("Delimiter: " + str(delimiter))
        print("Delimiter DataType : " + str(type(delimiter)))
        print(delimiter)
        num_of_column = length
        if int(num_of_column) == int(column_cnt):
            return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
            return_status[UtilityConstants_canada.RESULT_KEY] = "Column Number Matched"
            print("Column Number Matched")
        else:
            return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
            return_status[UtilityConstants_canada.RESULT_KEY] = "Column did not match"
            print("Column Number did not Matched")
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while reading number of columns from the file: " + str(err)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = errmsg
        return return_status


def audit_log_utility(audit_list):
    """
       Purpose : This code counts number of columns in a file.
       :param :audit_list: List having step wise status for each file
       :return:
    """
    return_status = dict()
    file_path = UtilityConstants_canada.AUDIT_FILE_PATH + str(date.today()) + ".csv"
    print(file_path)
    try:

        logging.info("Writing to audit log file")
        with open(file_path, 'a') as outcsv:
            # configure writer to write standard csv file
            writer = csv.writer(outcsv, delimiter=',', quotechar='|', quoting=csv.QUOTE_MINIMAL, lineterminator='\n')

            for item in audit_list:
                writer.writerow([item[0], item[1], item[2], item[3]])

        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "Audit Complete"
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while uploading audit table ..." + str(err)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "Audit failed"
        return return_status


def s3_file_upload_utility(file_path, bucket, key):
    """
       Purpose : This code counts number of columns in a file.
       :param file_path :Path of local file
       :param bucket: Name of the S3 bucket
       :param key : Object key of S3 bucket
       :return:
    """
    return_status = dict()
    s3_client = get_s3_connection()
    try:

        logging.info("Uploading file to S3 location...")
        s3_client.upload_file(file_path, bucket, key)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "S3 Upload Complete"
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while uploading audit table to S3 ..." + str(err)
        logging.error(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = "S3 Upload failed"
        return return_status

def get_object_data_metadata_v2(get_country_code,bucket_name):

    return_status = dict()
    file_attribute = dict()
    result_list = []
    s3 = get_s3_resource()
    set_File_Name=str(get_country_code)+'_'+UtilityConstants_canada.METADATA_FILE_NAME
    #set_File_Path=UtilityConstants_canada.OBJECT_DATA_METADATA+set_File_Name
    print("Setting File Name: "+set_File_Name)
    try:
        logging.info("Reading configs from object_data_metadata file")
        print("Reading configs from object_data_metadata file")
        print(bucket_name)
        print(UtilityConstants_canada.OBJECT_DATA_METADATA+set_File_Name)
        obj = s3.Object(bucket_name,UtilityConstants_canada.OBJECT_DATA_METADATA+set_File_Name.strip())
        print("Printing Contents")
        iterator = -1
        contents = obj.get()['Body'].read().decode(encoding="utf-8", errors="ignore")
        #print(contents)

        line1 = contents.splitlines()
        for line in reader(line1, skipinitialspace=True, delimiter=','):
            if iterator == -1:
                print("Inside If block")
                iterator += 1
                continue
            else:

                file_attribute[UtilityConstants_canada.FILE_PATTERN] = line[0]
                file_attribute[UtilityConstants_canada.FILE_EXTENSION] = line[1]
                file_attribute[UtilityConstants_canada.FILE_ARCHIVE_PATH] = line[2]
                file_attribute[UtilityConstants_canada.FIE_STAGE_PATH] = line[3]
                file_attribute[UtilityConstants_canada.FILE_REJECT_PATH] = line[4]
                file_attribute[UtilityConstants_canada.FILE_DELIMITER] = str(line[5])
                file_attribute[UtilityConstants_canada.FILE_COLUMN_CNT] = line[6]
                file_attribute[UtilityConstants_canada.SKIP_ROWS] = line[7]
                file_attribute[UtilityConstants_canada.EXTENSION_CHECK_FLG] = line[8]
                file_attribute[UtilityConstants_canada.COLUMN_CHECK_FLG] = line[9]
                file_attribute[UtilityConstants_canada.ACTIVE_FLG] = line[10]
                file_attribute[UtilityConstants_canada.NAME_PERCENTAGE_FIELDS] = line[11]
                file_attribute[UtilityConstants_canada.NAME_DATE_FIELDS] = line[12]
                file_attribute[UtilityConstants_canada.DATE_FIELDS_FORMAT] = line[13]
                file_attribute[UtilityConstants_canada.FORMAT_TO_INT] = line[14]
                file_attribute[UtilityConstants_canada.FORMAT_TO_FLOAT] = line[15]
                file_attribute[UtilityConstants_canada.SET_DECIMAL_PLACE_FOR_FLOAT_TYPE] = line[16]

                result_list.insert(iterator, file_attribute.copy())
                iterator += 1

        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.SUCCESS_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = result_list

        logging.info("Config File read complete ....")
        print("Config File read complete ....")
        return return_status
    except Exception as err:
        errmsg = "Something went wrong while reading File Metadata" + str(err)
        logging.error(errmsg)
        print(errmsg)
        return_status[UtilityConstants_canada.STATUS_KEY] = UtilityConstants_canada.FAILED_KEY
        return_status[UtilityConstants_canada.RESULT_KEY] = result_list
        return return_status
