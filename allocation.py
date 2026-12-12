# =========================================================
# PRIORITY BASED FOOD ALLOCATION
# =========================================================


# =========================================================
# CALCULATE PRIORITY SCORE
# =========================================================

def calculate_priority(urgency, people_in_need):
    """
    Calculate priority score for an NGO food request.

    Higher score = Higher priority.
    """

    score = 0

    # -----------------------------------------------------
    # URGENCY SCORE
    # -----------------------------------------------------

    if urgency == 1:
        score += 50

    elif urgency == 2:
        score += 30

    else:
        score += 10

    # -----------------------------------------------------
    # PEOPLE IN NEED SCORE
    # -----------------------------------------------------

    if people_in_need >= 50:
        score += 40

    elif people_in_need >= 20:
        score += 30

    elif people_in_need >= 10:
        score += 20

    else:
        score += 10

    return score


# =========================================================
# GET PENDING FOOD REQUESTS
# =========================================================

def get_pending_requests(db):
    """
    Get pending NGO food requests along with
    NGO priority information and food details.
    """

    cursor = None

    try:

        cursor = db.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                fr.id AS request_id,
                fr.ngo_id,
                fr.donation_id,
                fr.requested_quantity,
                fr.request_time,
                fr.status,

                n.ngo_name,
                n.people_in_need,
                n.urgency,

                fd.food_name,
                fd.quantity AS available_quantity,
                fd.food_type,
                fd.location,
                fd.status AS food_status,

                u.name AS donor_name

            FROM food_requests fr

            INNER JOIN ngos n
                ON fr.ngo_id = n.id

            INNER JOIN food_donations fd
                ON fr.donation_id = fd.id

            INNER JOIN users u
                ON fd.donor_id = u.id

            WHERE LOWER(fr.status) = 'pending'
              AND LOWER(fd.status) = 'available'

            ORDER BY fr.id DESC
        """)

        requests = cursor.fetchall()

        return requests

    except Exception as error:

        print("GET PENDING REQUESTS ERROR:", error)

        return []

    finally:

        if cursor:
            cursor.close()


# =========================================================
# CALCULATE PRIORITY FOR ALL PENDING REQUESTS
# =========================================================

def get_priority_requests(db):
    """
    Get pending food requests and calculate
    priority score for each NGO request.
    """

    requests = get_pending_requests(db)

    for req in requests:

        req["priority_score"] = calculate_priority(
            req["urgency"],
            req["people_in_need"]
        )

    # -----------------------------------------------------
    # HIGHEST PRIORITY FIRST
    # -----------------------------------------------------

    requests.sort(
        key=lambda x: x["priority_score"],
        reverse=True
    )

    return requests