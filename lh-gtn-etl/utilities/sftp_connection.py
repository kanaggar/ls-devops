import sys
import ftplib
import ssl
from io import BytesIO
import io
import boto3
import datetime
from datetime import datetime
import yaml
from dateutil import parser
import glue_job_util

loddatetime = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")

class ImplicitFTP_TLS(ftplib.FTP_TLS):
    """FTP_TLS subclass that automatically wraps sockets in SSL to support implicit FTPS."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sock = None

    @property
    def sock(self):
        """Return the socket."""
        return self._sock

    @sock.setter
    def sock(self, value):
        """When modifying the socket, ensure that it is ssl wrapped."""
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value)
        self._sock = value


print("*********Start Process********")
response = glue_job_util.get_table_items("di_control_table", "Job_1003")
sftp_file_name = ''
sftp_path = ''
file_date_value = ''
bucket_name = ''
for get_item in response:
    sftp_file_name = str(get_item['source_table'])
    sftp_path = str(get_item['source_schema'])
    bucket_name = str(get_item['destination_path'])
    last_process_date = str(get_item['incremental_column_value'])

ftp_client = ImplicitFTP_TLS()
ftp_client.connect(host='lifescan.sharefileftp.com', port=990)
ftp_client.login(user='u23d988f2b', passwd='jfhh swdc gr3v onkw')
ftp_client.prot_p()
ftp_client.cwd(sftp_path)
utc_time = glue_job_util.get_sftp_file_timestamp(ftp_client, sftp_file_name)
print("*************utc_time*****************",utc_time)
ftp_client.quit()
if len(last_process_date) > 1:
    print("last_process_date not empty")
    last_modi_timestamp = datetime.strptime(last_process_date, '%Y-%m-%d %H:%M:%S')
    file_timestamp = datetime.strptime(utc_time, '%Y-%m-%d %H:%M:%S')
    if file_timestamp > last_modi_timestamp:
        print("******S3 Process*******")
        glue_job_util.s3_write(ftp_client, sftp_file_name)
    else:
        print("******File already Processed in S3*******")
else:
    print("last_process_date empty")
    update_resp = glue_job_util.get_table_update_item("di_control_table", "Job_1003", str(utc_time))
    glue_job_util.s3_write(ftp_client, sftp_file_name)
print("Dir information end")
