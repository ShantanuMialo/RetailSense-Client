import requests

llm_api_url = "http://106.51.37.159:11434/v1/chat/completions"
# 106.51.37.159
# 192.168.20.135

text = """I recently purchased the XYZ smartphone, and I must say, 
        it has exceeded my expectations in every way. The design is sleek and modern, with a comfortable grip that makes it easy to hold. 
        The display is vibrant and sharp, providing an excellent viewing experience for videos and photos."""

payload = {
"model": "llama3.1:8b",
"messages": [
    {
    "role": "system",
    "content": """You are the text sentiment prediction and summary expert. Your task is to provide the summary for the given text, 
        and also provide the sentiment analysis as star rating out of 5 stars[from 1 to 5],
        Where 1 is very dissatisfied, 2 is dissatisfied, 3 is neutral, 4 is satisfied, and 5 is very satisfied.
        Format the output as: {'summary': <summary_text>, 'sentiment': <number_of_stars>}.
        """
    },
    {
    "role": "user",
    "content": "*** "+ text + " ***"
    }
],
"stream": False
}

try:
    r = requests.post(llm_api_url, json=payload, verify=False, timeout=60)
    r.raise_for_status()
    if r.status_code == requests.codes.ok:
        r_data = r.json()
        print(type(r_data))
        print(r_data)
        print()
        print('len', len(r_data['choices']))
        output = r_data['choices'][0]['message']['content']
        print()
        print(f'{output}')
        print(type(output))
        output = eval(output)
        print(type(output))
        print(f"Summary: {output['summary']}")
        print(f"Sentiment (stars): {output['sentiment']}")
        
except Exception as e:
    print(f'error in processing_with_llm - {e}')

