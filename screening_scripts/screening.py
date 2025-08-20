#screening.py

import requests

from boycott_tech import check_company_in_dataset
from boycott_consumer import check_company_status

class Screening:
    def __init__(self):
        self.API_KEY = 'sandbox-ab784f81-f085-4c24-983c-213e4949e604'
        self.BASE_URL = "https://api.zoya.finance/graphql"  # GraphQL endpoint       


    #returns true if given stock is ethical, and false otherwise
    def is_ethical(self, stock_symbol):
        halal = self.halal_screening(stock_symbol)
        boycott = self.boycott_screening(stock_symbol)

        if(halal and not boycott):
            return True
        else:
            return False

    #returns true if halal, and false otherwise.
    def halal_screening(self, stock_symbol):        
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
            'Authorization': f'Bearer {self.API_KEY}',
            'Content-Type': 'application/json'
        }

        # Send the GraphQL query in the request body
        response = requests.post(self.BASE_URL, json={'query': query, 'variables': variables}, headers=headers)


        # Handle different HTTP responses
        if response.status_code == 200:
            data = response.json()

            # Check if the response contains the compliance data
            compliance_report = data.get('data', {}).get('basicCompliance', {}).get('report', None)

            if compliance_report:
                # Extract compliance data
                compliance_status = compliance_report.get('status', 'Unknown')

                if compliance_status.lower() == 'compliant':
                    return True
                else:
                    return False
            else:
                print(f"No compliance report found for {stock_symbol}.")
                return False
        else:
            print(f"Error: Unable to fetch data for {stock_symbol}. Status Code: {response.status_code}")
            print(f"Message: {response.text}")
            return False


    #returns true if avoided, and false otherwise
    def boycott_screening(self, stock_symbol):
        company_name = self._symbol_to_name(stock_symbol)

        boycott_consumer = self._boycott_tech_screening(company_name)

        boycott_tech = self._boycott_consumer_screening(company_name)

        if(boycott_consumer or boycott_tech):
            return True
        else:
            return False


    #returns true if avoided, and false otherwise
    def _boycott_tech_screening(self, company_name):
        company = check_company_in_dataset(company_name)

        if company:
            return True
        else:
            return False


    #returns true if avoided, and false otherwise
    def _boycott_consumer_screening(self, company_name):
        # check_company_status.py
        
        result = check_company_status(company_name)

        if result:
            return True
        else:
            return True


    #returns name of company with given symbol (if found in Zoya)
    def _symbol_to_name(self, stock_symbol):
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
            'Authorization': f'Bearer {self.API_KEY}',
            'Content-Type': 'application/json'
        }

        # Send the GraphQL query in the request body
        response = requests.post(self.BASE_URL, json={'query': query, 'variables': variables}, headers=headers)

        # Debugging: Print the response for more details
        print(f"Request URL: {self.BASE_URL}")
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
                return company_name
            else:
                print(f"No data found for stock symbol {stock_symbol}.")
        else:
            print(f"Error: Unable to fetch data for {stock_symbol}. Status Code: {response.status_code}")
            print(f"Message: {response.text}")





