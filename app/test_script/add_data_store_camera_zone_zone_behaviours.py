from ast import Store

import requests
import json

BASE_URL = "http://106.51.226.42:9990"

def create_organization(name, created_by):
    url = f"{BASE_URL}/organizations"

    payload = {
        "name": name,
        "created_by": created_by
    }

    try:
        response = requests.post(url, json=payload)
        data = response.json()

        print(f"[{name}] Status:", response.status_code)

        if data.get("status") == 1:
            print(f"✅ Organization Created -> Name: {name}, ID: {data.get('id')}, Key: {data.get('key')}")
            return data
        else:
            print(f"❌ Failed -> Name: {name}, Response:", data)

    except Exception as e:
        print(f"Error creating organization [{name}]:", str(e))

def create_store(name, organization_id, created_by):
    url = f"{BASE_URL}/stores"
    payload = {
        "name": name,
        "organization_id": organization_id,
        "created_by": created_by
    }

    try:
        response = requests.post(url, json=payload)
        print("Create Store Status:", response.status_code)
        print("Response:", response.json())
        return response.json()
    except Exception as e:
        print("Error in create_store:", str(e))

def create_camera(name, ip_address, device_id, rtsp_url, store_id, created_by):
    url = f"{BASE_URL}/cameras"
    payload = {
        "name": name,
        "ip_address": ip_address,
        "device_id": device_id,
        "rtsp_url": rtsp_url,
        "store_id": store_id,
        "created_by": created_by
    }

    try:
        response = requests.post(url, json=payload)
        print(f"[{name}] Status:", response.status_code)

        data = response.json()
        if data.get("status") == 1:
            camera_id = data.get("id")
            print(f"✅ Camera Created -> Name: {name}, ID: {camera_id}")
            return camera_id
        else:
            print(f"❌ Failed -> Name: {name}, Response:", data)

    except Exception as e:
        print(f"Error creating camera [{name}]:", str(e))


def create_zone(name, roi, camera_id, created_by):
    url = f"{BASE_URL}/zones"
    payload = {
        "name": name,
        "roi": roi,
        "camera_id": camera_id,
        "created_by": created_by
    }

    try:
        response = requests.post(url, json=payload)
        data = response.json()

        print(f"[{name}] Status:", response.status_code)

        if data.get("status") == 1:
            print(f"✅ Zone Created -> Name: {name}, ID: {data.get('id')}")
        else:
            print(f"❌ Failed -> Name: {name}, Response:", data)

        return data

    except Exception as e:
        print(f"Error in create_zone [{name}]:", str(e))

def create_zone_behaviour_assignment(zone_id, behaviour_id, config, created_by):
    url = f"{BASE_URL}/zone_behaviour_assignments"
    payload = {
        "zone_id": zone_id,
        "behaviour_id": behaviour_id,
        "config": config,
        "created_by": created_by
    }

    try:
        response = requests.post(url, json=payload)
        print("Create ZBA Status:", response.status_code)
        print("Response:", response.json())
        return response.json()
    except Exception as e:
        print("Error in create_zone_behaviour_assignment:", str(e))


if __name__ == "__main__":
    # create_organization("Textail", 1)
    #✅ Organization Created -> Name: Textail, ID: 3, Key: 3facc04e-027f-4808-a4ca-dfe7f5093a18

    #####################################################################

    # store_resp = create_store(
    #     name="MG Road Store",
    #     organization_id=3,
    #     created_by=1
    # )
    
    # print("Store Creation Response:", store_resp)
    #  Store Creation Response: {'id': 6, 'key': '17d1c91e-3c5f-4805-bfc5-876b69cf0e20', 'status': 1}

    #####################################################################
    
    # store_id = 6
    # created_by = 1
    

    # camera_names = [
    #     "Entrance / Exit",
    #     "Men’s Casual Wear",
    #     "Men’s Formal Wear",
    #     "Women’s Casual Wear",
    #     "Women’s Formal Wear",
    #     "New Arrivals",
    #     "Discount Section",
    # ]
    
    # base_ip = "192.168.1."
    # base_rtsp = "rtsp://admin:cam123@192.168.1.{}/stream"

    # for idx, name in enumerate(camera_names, start=1):
    #     ip_address = base_ip + str(100 + idx)
    #     device_id = 1
    #     rtsp_url = base_rtsp.format(100 + idx)

    #     create_camera(
    #         name=name,
    #         ip_address=ip_address,
    #         device_id=device_id,
    #         rtsp_url=rtsp_url,
    #         store_id=store_id,
    #         created_by=created_by
    #     )
    
    #####################################################################
    
    camera_mapping = {
        "Entrance / Exit":17,
        "Men’s Casual Wear":18,
        "Women’s Casual Wear":20,
        "Women’s Formal Wear":21,
        "New Arrivals":22,
        "Discount Section":23,
    }

    # Default ROI (full frame — adjust if needed)
    default_roi = "0,0,1920,1080"

    created_by = 1
    
    for name, camera_id in camera_mapping.items():
        create_zone(
            name=name+"_Zone",
            roi=default_roi,
            camera_id=camera_id,
            created_by=created_by
        )
    
    #######################################################################
    
    zone_mapping = {
        "Entrance / Exit":15,
        "Men’s Casual Wear":16,
        "Men’s Formal Wear":17,
        "Women’s Casual Wear":18,
        "Women’s Formal Wear":19,
        "New Arrivals":20,
        "Discount Section":21,
    }
    
    for zone_name, zone_id in zone_mapping.items():
        if zone_id == 15:
            behaviour_id = 1
            config = {
                            "counter_line_1":850,
                            "counter_line_2":950,
                            "point_for_count":"center",
                            "each_frame_processing": True,
                            "processing_flag": 0,
                            "help": ["each_frame_processing set only to 'true'",
                                    "processing_flag set only to 0 (device)"
                            ]
                        }
            created_by = 1
        
            create_zone_behaviour_assignment(zone_id, behaviour_id, config, created_by)
        
        else:
            behaviour_id = 2
            config = {"minimum_time_threshold":10,
                        "each_frame_processing": True,
                        "processing_flag": 0,
                        }
            created_by = 1
        
            create_zone_behaviour_assignment(zone_id, behaviour_id, config, created_by)
    
    ##########################################################################
    
    # outputs ####################################3
    
    #{'id': 4, 'key': 'c6533b54-71ba-417c-8720-0d3f4cbf8e59', 'status': 1}

    """
        ✅ Camera Created -> Name: Entrance / Exit, ID: 5
        [Display Area (New Arrivals)] Status: 200
        ✅ Camera Created -> Name: Display Area (New Arrivals), ID: 6
        [Casual Shoes Section] Status: 200
        ✅ Camera Created -> Name: Casual Shoes Section, ID: 7
        [Formal Shoes Section] Status: 200
        ✅ Camera Created -> Name: Formal Shoes Section, ID: 8
        [Sports Shoes Section] Status: 200
        ✅ Camera Created -> Name: Sports Shoes Section, ID: 9
        [Kids Section] Status: 200
        ✅ Camera Created -> Name: Kids Section, ID: 10
    """
        
    """
        [Entrance / Exit_Zone] Status: 200
        ✅ Zone Created -> Name: Entrance / Exit_Zone, ID: 8
        [Display Area (New Arrivals)_Zone] Status: 200
        ✅ Zone Created -> Name: Display Area (New Arrivals)_Zone, ID: 3
        [Casual Shoes Section_Zone] Status: 200
        ✅ Zone Created -> Name: Casual Shoes Section_Zone, ID: 4
        [Formal Shoes Section_Zone] Status: 200
        ✅ Zone Created -> Name: Formal Shoes Section_Zone, ID: 5
        [Sports Shoes Section_Zone] Status: 200
        ✅ Zone Created -> Name: Sports Shoes Section_Zone, ID: 6
    """

    """
        Create ZBA Status: 200
        Response: {'id': 8, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 9, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 10, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 11, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 12, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 13, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 14, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 15, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 16, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 17, 'status': 1}
    """
    
####################################3

# Store Creation Response: {'id': 5, 'key': 'd43ab247-46e3-4a49-a932-6a9f714f0abe', 'status': 1}

    """
        [Entrance / Exit] Status: 200
        ✅ Camera Created -> Name: Entrance / Exit, ID: 11
        [New Arrivals] Status: 200
        ✅ Camera Created -> Name: New Arrivals, ID: 12
        [Casual Section] Status: 200
        ✅ Camera Created -> Name: Casual Section, ID: 13
        [Formal Section] Status: 200
        ✅ Camera Created -> Name: Formal Section, ID: 14
        [Sports Section] Status: 200
        ✅ Camera Created -> Name: Sports Section, ID: 15
        [Kids Section] Status: 200
        ✅ Camera Created -> Name: Kids Section, ID: 16

    """
    
    """
        [Entrance / Exit_Zone] Status: 200
        ✅ Zone Created -> Name: Entrance / Exit_Zone, ID: 9
        [New Arrivals_Zone] Status: 200
        ✅ Zone Created -> Name: New Arrivals_Zone, ID: 10
        [Casual Section_Zone] Status: 200
        ✅ Zone Created -> Name: Casual Section_Zone, ID: 11
        [Formal Section_Zone] Status: 200
        ✅ Zone Created -> Name: Formal Section_Zone, ID: 12
        [Sports Section_Zone] Status: 200
        ✅ Zone Created -> Name: Sports Section_Zone, ID: 13
        [Kids Section_Zone] Status: 200
        ✅ Zone Created -> Name: Kids Section_Zone, ID: 14

    """
    
    """
        Create ZBA Status: 200
        Response: {'id': 18, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 19, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 20, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 21, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 22, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 23, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 24, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 25, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 26, 'status': 1}
        Create ZBA Status: 200
        Response: {'id': 27, 'status': 1}
    """