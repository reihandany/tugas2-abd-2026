import joblib
import pandas as pd
from pathlib import Path

# 1. LOAD MODEL
MODEL_PATH = Path(__file__).resolve().parent / "Decision_Tree_Model.pkl"
model = joblib.load(MODEL_PATH)

print("=" * 60)
print("DECISION TREE CLASSIFICATION - EXTERNAL TESTING")
print("=" * 60)
# fk

# 2. DATA TESTING EKSTERNAL
test_data = [
    {
        "CreatedDate": "2024-12-26 08:15:00",
        "RequestType": "Bulky Items",
        "RequestSource": "Mobile App",
        "CreatedByUserOrganization": "Self Service",
        "MobileOS": "Android",
        "Anonymous": "No",
        "AddressVerified": "Yes",
        "ZipCode": 90001,
        "Latitude": 34.0522,
        "Longitude": -118.2437,
        "APC": "South Los Angeles APC",
        "CD": 9.0,
        "NCName": "South Park",
        "PolicePrecinct": "SOUTHWEST"
    },
    {
        "CreatedDate": "2024-12-26 10:30:00",
        "RequestType": "Graffiti Removal",
        "RequestSource": "Call",
        "CreatedByUserOrganization": "LASAN",
        "MobileOS": None,
        "Anonymous": "Yes",
        "AddressVerified": "Yes",
        "ZipCode": 90012,
        "Latitude": 34.0614,
        "Longitude": -118.2450,
        "APC": "Central APC",
        "CD": 13.0,
        "NCName": "Chinatown",
        "PolicePrecinct": "CENTRAL"
    },
    {
        "CreatedDate": "2024-12-27 14:45:00",
        "RequestType": "Single Streetlight Issue",
        "RequestSource": "Mobile App",
        "CreatedByUserOrganization": "Self Service",
        "MobileOS": "iOS",
        "Anonymous": "No",
        "AddressVerified": "No",
        "ZipCode": 90025,
        "Latitude": 34.0440,
        "Longitude": -118.4480,
        "APC": "West Los Angeles APC",
        "CD": 5.0,
        "NCName": "Westwood",
        "PolicePrecinct": "WEST LOS ANGELES"
    },
    {
        "CreatedDate": "2024-12-28 19:20:00",
        "RequestType": "Multiple Streetlight Issue",
        "RequestSource": "Self Service",
        "CreatedByUserOrganization": "Self Service",
        "MobileOS": None,
        "Anonymous": "No",
        "AddressVerified": "Yes",
        "ZipCode": 90033,
        "Latitude": 34.0490,
        "Longitude": -118.2100,
        "APC": "East Los Angeles APC",
        "CD": 14.0,
        "NCName": "Boyle Heights",
        "PolicePrecinct": "HOLLENBECK"
    },
    {
        "CreatedDate": "2024-12-29 07:00:00",
        "RequestType": "Street Tree Trimming",
        "RequestSource": "Internet",
        "CreatedByUserOrganization": "Self Service",
        "MobileOS": None,
        "Anonymous": "Yes",
        "AddressVerified": "No",
        "ZipCode": 90026,
        "Latitude": 34.0780,
        "Longitude": -118.2600,
        "APC": "Silver Lake APC",
        "CD": 13.0,
        "NCName": "Silver Lake",
        "PolicePrecinct": "NORTHEAST"
    }
]


# 3. PREDICTION
df_test = pd.DataFrame(test_data)

# Feature engineering tanggal
df_test["CreatedDate"] = pd.to_datetime(
    df_test["CreatedDate"]
)

df_test["CreatedYear"] = df_test["CreatedDate"].dt.year
df_test["CreatedMonth"] = df_test["CreatedDate"].dt.month
df_test["CreatedDay"] = df_test["CreatedDate"].dt.day
df_test["CreatedHour"] = df_test["CreatedDate"].dt.hour
df_test["CreatedDayOfWeek"] = (
    df_test["CreatedDate"].dt.dayofweek
)

df_test = df_test.drop(columns=["CreatedDate"])

# Prediksi menggunakan Pipeline
predictions = model.predict(df_test)

# Probabilitas prediksi
probabilities = model.predict_proba(df_test)


# 4. HASIL PREDIKSI
results = []

for i, prediction in enumerate(predictions):

    row = {
        "Test Data": f"Data {i + 1}",
        "Predicted Status": prediction
    }

    for status, probability in zip(
        model.classes_,
        probabilities[i]
    ):
        row[f"{status} (%)"] = round(
            probability * 100, 2
        )

    results.append(row)


results_df = pd.DataFrame(results)

print("\nHASIL PREDIKSI:")
print(results_df.to_string(index=False))