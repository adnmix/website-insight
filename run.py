import http.client

print("Starting API request...")

conn = http.client.HTTPSConnection("similarweb-traffic.p.rapidapi.com")

headers = {
    'x-rapidapi-key': "c0281c2a2dmsh33a85b88a3f3759p1ac273jsn8c8aa32c4891",
    'x-rapidapi-host': "similarweb-traffic.p.rapidapi.com"
}

print("Making request...")
conn.request("GET", "/traffic?domain=deuxdonna.com", headers=headers)

res = conn.getresponse()
print(f"Response status: {res.status}")
print(f"Response reason: {res.reason}")

data = res.read()
print(f"Data length: {len(data)}")

print("Response data:")
try:
    print(data.decode("utf-8"))
except UnicodeEncodeError:
    print("Response contains special characters. Saving to file...")
    with open("response.json", "wb") as f:
        f.write(data)
    print("Response saved to response.json")