import sys

sys.path.append("backend")

from cv_schema import ContactInfo, MasterCV

cv = MasterCV(
    contact=ContactInfo(
        full_name="Test User",
        email="test@example.com",
    )
)
print(cv.completeness_report())