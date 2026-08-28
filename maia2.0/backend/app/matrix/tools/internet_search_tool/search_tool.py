from langchain.agents import Tool
from langchain.utilities.google_search import GoogleSearchAPIWrapper
 
class InternetSearchTool:
    def __init__(self,  config ,**kwargs):
        self.global_config= config
        self.search = GoogleSearchAPIWrapper(google_api_key=self.global_config.GOOGLE_API_KEY, google_cse_id=self.global_config.GOOGLE_CSE_ID)
        self.tool = Tool(
            name="Search the internet",
            func=self.search.run,
            description="Useful to search the internet about a a given topic and return relevant results"
        )