import requests

from bs4 import BeautifulSoup


class InternetSearchHelpers:
    """
    Class for helper functions used for the feature: Internet Search
    """
    def scrape_content_from_urls(self, urls: str) -> list:
        """
        Scrapes the content from URLs and returns a list
        """
        urls = urls.split(';')
        docs = []

        for url in urls:
            doc = self.scrape_content_from_url(url.strip())
            docs.append(doc)
        
        return docs

    def scrape_content_from_url(self, url: str) -> dict:
        """
        Scrapes the content from a URL and returns it
        """
        response = requests.get(url)
        if response.status_code != 200:
            raise Exception(f"Failed to retrieve content from {url}")

        soup = BeautifulSoup(response.text, "html.parser")
        return {
            "name": self.create_filename_from_url(url),
            "content": soup.get_text(separator=" ", strip=True),
        }

    def create_filename_from_url(self, url: str) -> str:
        """
        Creates a filename from a URL.
        Eg: https://python.langchain.com/docs/modules/agents -> python-langchain-com-docs-modules-agents.txt
        """
        url = url.replace("https://", "").replace("/", "-").replace(".", "-")
        return f"{url}.txt"
