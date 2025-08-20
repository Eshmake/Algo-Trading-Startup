import requests

# Replace 'your_api_key' with your actual Zoya API key.
API_KEY = 'sandbox-ab784f81-f085-4c24-983c-213e4949e604'
BASE_URL = "https://api.zoya.finance/graphql"  # GraphQL endpoint

def get_company_name(stock_symbol):
    # Define the GraphQL query to get company details
    query = """
    query GetCompanyDetails($symbol: String!) {
      basicCompliance {
        report(symbol: $symbol) {
          symbol
          name
          exchange
        }
      }
    }
    """

    # Define the variables for the query
    variables = {
        'symbol': stock_symbol
    }

    # Set up the headers with the API key for authentication
    headers = {
        'Authorization': f'Bearer {API_KEY}',
        'Content-Type': 'application/json'
    }

    # Send the GraphQL query in the request body
    response = requests.post(BASE_URL, json={'query': query, 'variables': variables}, headers=headers)

    # Debugging: Print the response for more details
    print(f"Request URL: {BASE_URL}")
    print(f"Status Code: {response.status_code}")
    print(f"Response Headers: {response.headers}")
    print(f"Response Body: {response.text}")

    # Handle different HTTP responses
    if response.status_code == 200:
        data = response.json()

        # Check if the response contains the company data
        company_data = data.get('data', {}).get('basicCompliance', {}).get('report', None)

        if company_data:
            # Extract company name
            company_name = company_data.get('name', 'Unknown')
            print(f"The company for stock symbol {stock_symbol} is: {company_name}")
        else:
            print(f"No data found for stock symbol {stock_symbol}.")
    else:
        print(f"Error: Unable to fetch data for {stock_symbol}. Status Code: {response.status_code}")
        print(f"Message: {response.text}")

# Example usage:
if __name__ == '__main__':
    stock_symbol = input("Enter the stock symbol: ").strip().upper()
    get_company_name(stock_symbol)
