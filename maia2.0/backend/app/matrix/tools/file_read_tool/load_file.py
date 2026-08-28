import boto3
import docx
import io
from PyPDF2 import PdfReader
import csv
from pptx import Presentation
from utils.constant import MimeTypes
class FileDownloaderAndAnalyzer:
    def __init__(self, s3_filepaths: list[str],  config):
        self.s3_filepaths = s3_filepaths
        self.config = config


    def download_and_analyze(self):
        s3 = boto3.client("s3")

        try:
            print(
                f"File downloaded from S3 to, {self.s3_filepaths}, {self.config.DOCUMENT_BUCKET}"
            )
            files_content = []
            # Read each file by looping over file paths, s3_filepaths is an array of file paths
            for index, file_path in enumerate(self.s3_filepaths):
                get_file_response = s3.get_object(
                    Bucket=self.config.DOCUMENT_BUCKET, Key=file_path
                )
                content_type=get_file_response["ContentType"]
                if get_file_response:
                    index = index + 1

                    if content_type == MimeTypes.DOC or content_type == MimeTypes.DOCX:
                        # handle doc or docx files
                        document = docx.Document(docx=io.BytesIO(get_file_response["Body"].read()))

                        doc_file_content = ""
                        for paragraph in document.paragraphs:
                            doc_file_content = doc_file_content + paragraph.text
                        files_content.append("source id:" + str(index) + " " + doc_file_content)
                    elif content_type == MimeTypes.PDF:
                        # handle pdf files
                        reader = PdfReader(io.BytesIO(get_file_response["Body"].read()))
        
                        pdf_file_content = ""
                        for page in reader.pages:
                            pdf_file_content = pdf_file_content + page.extract_text()
                        files_content.append("source id:" + str(index) + " " + pdf_file_content)
                    elif content_type == MimeTypes.CSV:
                        # handle csv files
                        reader = csv.reader(io.StringIO(get_file_response["Body"].read().decode("utf-8")))
                        
                        csv_file_content = ""
                        for row in reader:
                            csv_file_content = csv_file_content + ",".join(row) + "\n"
    
                        files_content.append("source id:" + str(index) + " " + csv_file_content)
                    elif content_type == MimeTypes.PPTX:
                        # handle pptx files
                        reader = Presentation(io.BytesIO(get_file_response["Body"].read()))
                        
                        pptx_file_content = ""
                        for slide in reader.slides:
                            for shape in slide.shapes:
                                if hasattr(shape, 'text'): 
                                    pptx_file_content = pptx_file_content + shape.text
                        files_content.append("source id:" + str(index) + " " + pptx_file_content)
                    else:
                        # handle txt, vtt and xml files
                        file_content = get_file_response["Body"].read().decode("utf-8")
                        files_content.append("source id:" + str(index) + " " + file_content)
            return " ".join(files_content)

        except Exception as e:
            print(f"Error reading file from S3: {e}")
            raise Exception(e)
