
"""
# Replace 'your_api_key' with your actual Zoya API key.
API_KEY = 'sandbox-ab784f81-f085-4c24-983c-213e4949e604'
BASE_URL = "https://api.zoya.finance/v1/stocks"

def check_shariah_compliance(stock_symbol):
    # Construct the URL for the API call
    url = f"{BASE_URL}/{stock_symbol}/compliance"

    # Set up the headers with the API key for authentication
    headers = {
        'Authorization': f'Bearer {API_KEY}'
    }

    try:
        # Make the API request to Zoya
        response = requests.get(url, headers=headers)

        # Handle different HTTP responses
        if response.status_code == 200:
            data = response.json()

            # Extract the compliance information from the response
            compliance_status = data.get('compliance', 'Unknown')

            if compliance_status.lower() == 'compliant':
                print(f"{stock_symbol} is Shariah-compliant.")
            elif compliance_status.lower() == 'non_compliant':
                print(f"{stock_symbol} is not Shariah-compliant.")
            else:
                print(f"Shariah compliance status for {stock_symbol}: {compliance_status}")

        elif response.status_code == 204:
            print(f"No content returned for {stock_symbol}. It might be due to missing or incomplete data for this symbol.")
        
        else:
            # If the API request failed with other codes
            print(f"Error: Unable to fetch data for {stock_symbol}. Status Code: {response.status_code}")
            print(f"Message: {response.text}")

    except requests.exceptions.RequestException as e:
        print(f"An error occurred: {e}")

# Main execution
if __name__ == '__main__':
    stock_symbol = input("Enter the stock symbol (e.g., AAPL for Apple): ").strip().upper()
    check_shariah_compliance(stock_symbol)
"""
import requests

# Replace 'your_api_key' with your actual Zoya API key.
API_KEY = 'sandbox-ab784f81-f085-4c24-983c-213e4949e604'
BASE_URL = "https://api.zoya.finance/graphql"  # GraphQL endpoint

def check_shariah_compliance(stock_symbol):
    # Define the GraphQL query
    query = """
    query GetReport($symbol: String!) {
      basicCompliance {
        report(symbol: $symbol) {
          symbol
          name
          exchange
          status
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

        # Check if the response contains the compliance data
        compliance_report = data.get('data', {}).get('basicCompliance', {}).get('report', None)

        if compliance_report:
            # Extract compliance data
            compliance_status = compliance_report.get('status', 'Unknown')

            if compliance_status.lower() == 'compliant':
                print(f"{stock_symbol} is Shariah-compliant.")
            elif compliance_status.lower() == 'non_compliant':
                print(f"{stock_symbol} is not Shariah-compliant.")
            else:
                print(f"Shariah compliance status for {stock_symbol}: {compliance_status}")
        else:
            print(f"No compliance report found for {stock_symbol}.")
    else:
        print(f"Error: Unable to fetch data for {stock_symbol}. Status Code: {response.status_code}")
        print(f"Message: {response.text}")

# Main execution
if __name__ == '__main__':
    stock_symbol = input("Enter the stock symbol (e.g., AAPL for Apple): ").strip().upper()
    check_shariah_compliance(stock_symbol)
