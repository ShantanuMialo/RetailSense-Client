import base64

with open("/home/Saurav/Downloads/Pi7_Passport_Photo.jpeg", "rb") as image_file:
    encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
    base64_str = f"data:image/png;base64,{encoded_string}"
    with open("base64.txt", "w") as f:
        f.write(base64_str)