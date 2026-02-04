import requests
import time

llm_api_url = "http://172.212.104.94:5012/v1/chat/completions"
# 106.51.37.159
# 192.168.20.135

text = """good products, helpfull staffs, variety of products with reasonable prices"""
text = """product's prices are ok, but the staffs are not helpfull"""
text = """not that much product is available in the food section, but staffs are helpfull"""
#text = """lion running faster than humans"""

# payload = {
# "model": "llama3.1:8b",
# "messages": [
#     {
#     "role": "system",
#     "content": """You are the text sentiment prediction and summary expert. Your task is to provide the summary for the given text, 
#         and also provide the sentiment analysis as star rating out of 5 stars[from 1 to 5],
#         Where 1 is very dissatisfied, 2 is dissatisfied, 3 is neutral, 4 is satisfied, and 5 is very satisfied.
#         Format the output as: {'summary': <summary_text>, 'sentiment': <number_of_stars>}.
#         """
#     },
#     {
#     "role": "user",
#     "content": "*** "+ text + " ***"
#     }
# ],
# "stream": False
# }

pre_defined_feedback = {
    "1": {
        "1": "The staff is not cooperative",
        "2": "The store layout is confusing",
        "3": "Product availability is limited",
        "4": "Prices are too high for the quality",
        "5": "The checkout process is slow and inefficient"
    },
    "2": {
        "6": "The staff was unhelpful",
        "7": "The environment was uncomfortable",
        "8": "Limited product variety",
        "9": "Checkout process was slow",
        "26": "Pricing did not match the quality"
    },
    "3": {
        "10": "It was average",
        "11": "Nothing stood out",
        "12": "Just okay, nothing remarkable",
        "13": "Neither good nor bad",
        "14": "Indifferent experience"
    },
    "4": {
        "15": "Helpful staff",
        "16": "Good product variety",
        "17": "Reasonable prices",
        "18": "Comfortable environment",
        "19": "Efficient checkout process"
    },
    "5": {
        "20": "Excellent customer service",
        "21": "Wide variety of products",
        "22": "Great value for the price",
        "23": "Clean and organized store",
        "24": "Fast and smooth checkout"
    }
}

payload = {
"model": "llama3.1:8b",
"messages": [
    {
    "role": "system",
    "content": """You are the text sentiment prediction and summary expert for the customer feedbacks. Your task is to provide the summary for the given text, 
        and also provide the sentiment analysis as star rating out of 5 stars[from 1 to 5],
        Where 1 is very dissatisfied, 2 is dissatisfied, 3 is neutral, 4 is satisfied, and 5 is very satisfied. STRICTLY the rating should be 1 to 5, no other numbers like 0.

        and also, there are pre-defined feedbacks which are in the structure of key-value pairs,
            where each feedbacks are defined as star-ratings and in each star-ratings, number of feedbacks are defined with feedback_id.
        the structure of pre-defined-feedbacks are {rating_id :{feedback_id:feedback_text, feedback_id:feedback_text , ..}, rating_id :{feedback_id:feedback_text, feedback_id:feedback_text , ..}, ...}.
        So, the given PRE-DEFINE FEEDBACK are : ** """ + str(pre_defined_feedback) + """ ** 

         *** STRICT MATCHING RULES ***
        1. Match the given text with <PRE-DEFINE FEEDBACK> ONLY if the core subject (e.g., staff, price, layout, speed) is explicitly mentioned.
        2. DO NOT GUESS or infer a specific feedback ID if the user text is generic (e.g., "it was bad" or "good service"). If the text is vague, you MUST return None for the ID.
        3. Only include a feedback_id when you are highly confident the meaning is an exact match. 
        4. Prioritize accuracy over quantity; it is better to return None than an irrelevant tag.
        5. Do not match based on single words alone; match based on the full intent of the feedback.

        If the given text is matched with multiple <PRE-DEFINE FEEDBACK> then retrun all the <PRE-DEFINE FEEDBACK>.

        If the given text is matched with any of these pre-defined feedbacks, then
            return the output ONLY in this format of key-value pair: ***{'summary': <summary_text>, 'sentiment': <number_of_stars>, 'pre_defined_feedback_ids': <feedback_id>}***.
        
        If the given text is not matched with any of these pre-defined feedbacks, then
            return the output ONLY in this format- of key-value pair: ***{'summary': <summary_text>, 'sentiment': <number_of_stars>, 'pre_defined_feedback_ids': None}***.

        for matching the given text with the pre-defined feedbacks, use the method which provides good accuracy.
        If the given text is matched with more than one pre-defined feedbacks, then provide the pre_defined_feedback_ids as comma separated value.

        IF there are multiple pre_defined_feedback_ids are predicted, get its star rating and give the average only the star-rating for the corresponding pre_defined_feedback_ids and proved in integer.

        ***dont include any *special characters outside the output format* of key-value pair and in the response dont include any other text informations, 
        provide the output only in the key-value pair which is defined in the above line. And dont give any Notes or whatsoever none other than the
        output format. Eventhogh if the given feedback is not mathced with pre_defined_feedback, then also give it in the defined output format***

        ***STRICTLY GIVE THE RESPONSE IN THE DEFINED FORMAT ONLY WHAT EVER THE OUTPUT RESPONSE IS - NO OTHER DETAILS ARE NEEDED***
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
    start_t = time.time()
    r = requests.post(llm_api_url, json=payload, verify=False, timeout=360)
    print('time to response - ', time.time()-start_t)

    r.raise_for_status()
    if r.status_code == requests.codes.ok:
        r_data = r.json()
        # print(type(r_data))
        # print(r_data)
        # print()
        # print('len', len(r_data['choices']))
        output = r_data['choices'][0]['message']['content']
        print()
        print(type(output), output)
        print('#'*10)
        output = eval(output)

        print(f"Summary: {output['summary']}")
        print(f"Sentiment (stars): {output['sentiment']}")
        print(f"pre_defined_feedback_ids: {output['pre_defined_feedback_ids']}")
        
except Exception as e:
    print(f'error in processing_with_llm - {e}')

