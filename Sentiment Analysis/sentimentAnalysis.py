#sentiment.py

#imports
import pandas as pd

#financial news data
from langchain_community.document_loaders import NewsURLLoader

from transformers import AutoTokenizer, AutoModelForSequenceClassification
import scipy
import torch

from pydantic import BaseModel, Field
#from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_community.chat_models import ChatOllama

from tenacity import retry, RetryError, stop_after_attempt

import requests
from bs4 import BeautifulSoup

import textwrap

from llmSentimentClassification import LLMSentimentClassification

from sqlalchemy import create_engine, text


class SentimentAnalysis:
    def __init__(self):
        self.df = pd.DataFrame()
        self.engine = None

    def full_dictionary(self):
        pass

    def full_finBert(self):
        pass

    def full_llm(self):
        pass

    def clear_df(self):
        self.df = pd.DataFrame()

    def create_DB(self):
        self.engine = create_engine('sqlite:///sentiment_articles.db')
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS articles (
                    url TEXT PRIMARY KEY,
                    title TEXT,
                    date TEXT,
                    text TEXT,
                    lm_sentiment TEXT, 
                    lm_score1 REAL, 
                    lm_score2 REAL,
                    finbert_sentiment TEXT, 
                    finbert_score REAL,
                    created_at TEXT DEFAULT (datetime('now'))
                );
            """))

    def save_df_to_DB(self):
        if(self.engine is not None):
            self.df.to_sql('articles', self.engine, if_exists='replace', index=False)

    def add_df_to_DB(self):
        if(self.engine is not None):
            self.df.to_sql('articles', self.engine, if_exists='append', index=False)

    def upsert_articles(self):
        if self.engine is None or self.df.empty: return
        with self.engine.begin() as conn:
            for row in self.df.to_dict(orient="records"):
                conn.execute(text("""
                    INSERT INTO articles (url,title,date,text,lm_sentiment,lm_score1,
                                  lm_score2,finbert_sentiment,finbert_score)
                    VALUES (:url,:title,:date,:text,:lm_sentiment,:lm_score1,:lm_score2,
                                  :finbert_sentiment,:finbert_score)
                    ON CONFLICT(url) DO UPDATE SET
                        title=excluded.title,
                        
                """), row)

    



    #returns list of urls of given length for given ticker symbol
    def get_article_urls(self, ticker: str, max_articles: int = 10) -> list[str]:
        url = f"https://query1.finance.yahoo.com/v1/finance/search?q={ticker}"
        headers = {
            "User-Agent": "Mozilla/5.0"
        }

        res = requests.get(url, headers=headers)
        data = res.json()

        urls = []
        for item in data.get("news", []):
            link = item.get("link")
            if link and link.startswith("https://finance.yahoo.com"):
                urls.append(link)
            if len(urls) >= max_articles:
                break

        return urls
    

    #returns list of given number of urls for each ticker in a given ticker list
    def get_urls_from_tickers(self, tickers, max = 5):
        all_urls = []

        for t in tickers:
            links = self.get_article_urls(t, max_articles=max)
            all_urls.extend(links)

        # Deduplicate
        all_urls = list(set(all_urls))

        return all_urls
    

    #auto-generates a list of tickers
    def _auto_ticker_gen(self):
        pass


    def get_article_contents(self, urls):
        loader = NewsURLLoader(urls=urls)

        #load article data
        data = loader.load()

        #extract data into dataframes
        self.df = pd.DataFrame([{"title": d.metadata["title"], "text": d.page_content} for d in data])
    

    def dictionary_sentiment(self):

        self.df["text_clean"] = self.df["text"].apply(self._preprocessText)

        #load in LM dictionary
        lm_dict = pd.read_csv("Loughran-McDonald_MasterDictionary_1993-2024.csv")

        posWords = lm_dict[lm_dict["Positive"] != 0]["Word"].str.lower().to_list()
        negWords = lm_dict[lm_dict["Negative"] != 0]["Word"].str.lower().to_list()


        self.df["n"] = self.df["text_clean"].apply(lambda x: len(x.split()))

        self.df["n_pos"] = self.df["text_clean"].apply(lambda x: len([w for w in x.split() if w in posWords]))

        self.df["n_neg"] = self.df["text_clean"].apply(lambda x: len([w for w in x.split() if w in negWords]))


        #Calculate sentiment score of the texts (i.e. sentiment score is sum of sentiment scores of the text's words)

        self.df["lm_level"] = self.df["n_pos"] - self.df["n_neg"]

        self.df["lm_score1"] = (self.df["n_pos"] - self.df["n_neg"]) / self.df["n"]
        self.df["lm_score2"] = (self.df["n_pos"] - self.df["n_neg"]) / (self.df["n_pos"] + self.df["n_neg"])

        CUTOFF = 0.3

        self.df["lm_sentiment"] = self.df["lm_score2"].apply(lambda x: "positive" if x > CUTOFF else "negative" if x < -CUTOFF else "neutral")


    #preprocess article contents
    def _preprocessText(self, text):
        with open("StopWords_Generic.txt", "r") as f:
            stopwords = f.read().split("\n")[:-1]

        stopwords = [word.lower() for word in stopwords]
        
        words = text.split()
        words = [w.lower() for w in words]
        words = [w for w in words if w not in stopwords]
        words = [w for w in words if w.isalpha()]

        return " ".join(words)


    def finBert_sentiment(self):
        tokenizer = AutoTokenizer.from_pretrained("ProsusAI/finbert")
        model = AutoModelForSequenceClassification.from_pretrained("ProsusAI/finbert")

        #run model and store results as cols in dataframes
        self.df[["finbert_pos", "finbert_neg", "finbert_neu", "finbert_sentiment"]] = (self.df["text"].apply(lambda text: self._finbertSentiment(text, tokenizer, model)).apply(pd.Series))

        self.df["finbert_score"] = self.df["finbert_pos"] - self.df["finbert_neg"]
        

    def _finbertSentiment(self, text: str, tokenizer, model) -> tuple[float, float, float, str]:

        #No gradient descent used
        with torch.no_grad():
            inputs = tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)
            
            #run model on inputs
            outputs = model(**inputs)

            #obtain logits (i.e. prob. scores of classes)
            logits = outputs.logits

            #store scores as key, value pairs
            scores = {
                k: v
                for k, v in zip(
                    model.config.id2label.values(), 
                    scipy.special.softmax(logits.numpy().squeeze())
                )
            }

            #return scores and label of max score
            return (
                scores["positive"],
                scores["negative"],
                scores["neutral"],
                max(scores, key=scores.get)
            )
        

    def print_finBert_df(self):

        print(
            self.df[[
                "title",
                "text",
                "finbert_pos"
                "finbert_neg",
                "finbert_neu",
                "finbert_sentiment"
                "finbert_score",
            ]]
        )

    
    def llm_sentiment(self, model):
        modelType = ChatOllama(model=model, temperature=0.1)

        self.df[
            [f"{model}_sentiment", f"{model}_score", f"{model}_justification", f"{model}_main_entity"]
        ] = (self.df["text"].apply(lambda x: self._llmSentiment(x, modelType)).apply(pd.Series))



    def print_llm_df(self, model):
        
        print(self.df[
            [
                "title",
                "text",
                f"{model}_sentiment", 
                f"{model}_score", 
                f"{model}_justification", 
                f"{model}_main_entity"
            ]
        ])



    #provide justification for sentiment analyses by given model

    def print_llm_justification(self, model):

        print (textwrap.fill(self.df.iloc[0]["text"][:500] + "...") + "\n")
        print(f"{model}: " + textwrap.fill(self.df.iloc[0][f"{model}_justification"]) + "\n")



    @retry(stop=stop_after_attempt(5))
    def run_chain(self, text: str, chain) -> dict:
        return chain.invoke({"news": text}).dict()
    

    #LLM sentiment model, which receives text article, and outputs desired attribute values
    def _llmSentiment(self, text: str, llm) -> tuple[str, float, str, str]:

        #output parser
        parser = PydanticOutputParser(pydantic_object=LLMSentimentClassification)

        #input prompt
        prompt = PromptTemplate(
            template="Describe the sentiment of a text of financial news.\n{format_instructions}\n{news}\n",
            input_variables=["news"],
            partial_variables={"format_instructions": parser.get_format_instructions()}
        )

        #chain defined, which includes input prompt, LLM model, and output parser
        chain=  prompt / llm / parser

        try:
            #output received for given text article
            result = self.run_chain(text, chain)

            #parsed output attributes returned
            return(
                result["sentiment"],
                result["score"],
                result["justification"],
                result["main_entity"]
            )
        
        except RetryError as e:
            print(f"Error: {e}")
            return "error", 0, "", ""
        
        




    



