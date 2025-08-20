

"""
1. Collect time data for each article as attribute.
2. Systematize software into OOP.
3. Create DB to store results for each ticker (where tickers are attributes), 
   and have articles removed after set amt. of time.
"""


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


def get_yahoo_finance_news(ticker: str, max_articles: int = 10) -> list[str]:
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


tickers = ["MSFT", "AAPL", "TSLA", "GOOG"]
all_urls = []

for t in tickers:
    links = get_yahoo_finance_news(t, max_articles=5)
    all_urls.extend(links)

# Deduplicate
all_urls = list(set(all_urls))
print("Scraped URLs:", all_urls)


# URLs = ["https://finance.yahoo.com/news/live/trump-tariffs-live-updates-eu-vows-to-retaliate-if-us-sticks-with-baseline-10-tariff-200619916.html",
#             "https://finance.yahoo.com/news/fair-isaac-stock-falls-fannie-150510957.html",
#             "https://finance.yahoo.com/news/bank-stocks-drop-hsbc-becomes-153106968.html",
#             "https://finance.yahoo.com/news/feds-hunt-reason-cut-rates-100408425.html",
#             "https://finance.yahoo.com/news/why-tesla-robotaxi-stumble-win-142250366.html",
#             "https://finance.yahoo.com/news/why-goldman-sachs-thinks-stocks-223349761.html",
#             "https://finance.yahoo.com/news/clean-energy-stocks-drop-trumps-230302493.html",
#             "https://finance.yahoo.com/news/intel-stock-surges-chipmaker-cuts-220223712.html"
#             "https://finance.yahoo.com/news/worlds-top-copper-producer-chile-205930061.html",
#             "https://finance.yahoo.com/news/tesla-deeper-trouble-think-110025611.html"
#         ]

loader = NewsURLLoader(urls=all_urls)

#load article data
data = loader.load()

print(data)

#extract data into dataframes
df = pd.DataFrame([{"title": d.metadata["title"], "text": d.page_content} for d in data])



### Dictionary Approach:

#load in stop words
with open("StopWords_Generic.txt", "r") as f:
    stopwords = f.read().split("\n")[:-1]

stopwords = [word.lower() for word in stopwords]

#print(stopwords[:10])

#preprocess article contents
def preprocessText(text):
    words = text.split()
    words = [w.lower() for w in words]
    words = [w for w in words if w not in stopwords]
    words = [w for w in words if w.isalpha()]

    return " ".join(words)


df["text_clean"] = df["text"].apply(preprocessText)

#print(df)

#load in LM dictionary
lm_dict = pd.read_csv("Loughran-McDonald_MasterDictionary_1993-2024.csv")

posWords = lm_dict[lm_dict["Positive"] != 0]["Word"].str.lower().to_list()
negWords = lm_dict[lm_dict["Negative"] != 0]["Word"].str.lower().to_list()


df["n"] = df["text_clean"].apply(lambda x: len(x.split()))

df["n_pos"] = df["text_clean"].apply(lambda x: len([w for w in x.split() if w in posWords]))

df["n_neg"] = df["text_clean"].apply(lambda x: len([w for w in x.split() if w in negWords]))


#Calculate sentiment score of the texts (i.e. sentiment score is sum of sentiment scores of the text's words)

df["lm_level"] = df["n_pos"] - df["n_neg"]

df["lm_score1"] = (df["n_pos"] - df["n_neg"]) / df["n"]
df["lm_score2"] = (df["n_pos"] - df["n_neg"]) / (df["n_pos"] + df["n_neg"])

CUTOFF = 0.3

df["lm_sentiment"] = df["lm_score2"].apply(lambda x: "positive" if x > CUTOFF else "negative" if x < -CUTOFF else "neutral")

#print(df)



### FinBert Approach:

# Bert algorithm converts text input into tokens that are used to produce vecter embeddings/representations, 
# which are then applied to 3 different classifiers that output the pos., neutral, and neg. probabilites (as softmax values) of the text.

tokenizer = AutoTokenizer.from_pretrained("ProsusAI/finbert")
model = AutoModelForSequenceClassification.from_pretrained("ProsusAI/finbert")

def finbertSentiment(text: str) -> tuple[float, float, float, str]:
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

#run model and store results as cols in dataframes
df[["finbert_pos", "finbert_neg", "finbert_neu", "finbert_sentiment"]] = (df["text"].apply(finbertSentiment).apply(pd.Series))

df["finbert_score"] = df["finbert_pos"] - df["finbert_neg"]

"""
print(
    df[
        "title",
        "text",
        "finbert_pos"
        "finbert_neg",
        "finbert_neu",
        "finbert_sentiment"
        "finbert_score",
    ]
)
"""


### LLM Approach:


# Create Pydantic model to define desired output format, and to produce a PydanticOutputParser 
# to both insert output def. into LLM prompt, and parse output of the model.


#Pydantic model, which provides output parsing format
class LLMSentimentClassification(BaseModel):
    
    sentiment: str = Field(
        ...,
        description= "sentiment of text",
        enum = ["positive", "negative", "neutral"]
    )

    score: float = Field(
        ..., 
        description= "score of sentiment",
        ge=-1,
        le=1 
    )

    justification: str = Field(
        ...,
        description= "justification of sentiment"
    )
    
    main_entity: str = Field(
        ..., 
        description= "main entity discussed in text"
    )



@retry(stop=stop_after_attempt(5))
def run_chain(text: str, chain) -> dict:
    return chain.invoke({"news": text}).dict()
    

#LLM sentiment model, which receives text article, and outputs desired attribute values
def llm_sentiment(text: str, llm) -> tuple[str, float, str, str]:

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
        result = run_chain(text, chain)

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
    

#run model w/ llama2 LLM

llama2 = ChatOllama(model="llama2", temperature=0.1)

df[
    ["llama2_sentiment", "llama2_score", "llama2_justification", "llama2_main_entity"]
] = (df["text"].apply(lambda x: llm_sentiment(x, llama2)).apply(pd.Series))


"""
print(df[
    [
        "title",
        "text",
        "llama2_sentiment", 
        "llama2_score", 
        "llama2_justification", 
        "llama2_main_entity"
    ]
])
"""


#run model w/ mixtral LLM

mixtral = ChatOllama(model="dolphin-mixtral:latest", temperature=0.1)

df[
    [
        "mixtral_sentiment", 
        "mixtral_score", 
        "mixtral_justification", 
        "mixtral_main_entity"
    ]
] = (df["text"].apply(lambda x: llm_sentiment(x, mixtral)).apply(pd.Series))


"""
print(df[
    [
        "title",
        "text",
        "mixtral_sentiment", 
        "mixtral_score", 
        "mixtral_justification", 
        "mixtral_main_entity"
    ]
])
"""

#provide justification for sentiment analyses by both models

import textwrap

"""
print (textwrap.fill(df.iloc[0]["text"][:500] + "...") + "\n")
print("Llama2: " + textwrap.fill(df.iloc[0]["llama2_justification"]) + "\n")
print("Mixtral: " + textwrap.fill(df.iloc[0]["mixtral_justification"]))
"""
