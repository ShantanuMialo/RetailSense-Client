from web_api import app

#conda activate retailsense_1
#export DATABASE_URL='postgresql://mialo:admin123@0.0.0.0:5432/retailsense_client'

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=9990)
