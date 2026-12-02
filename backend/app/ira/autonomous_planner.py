def add_business_objective(objective_id, objective_statement, owner_id):
    return "pending"

def decompose_objective(objective_id):
    return []

def get_next_task(agent_type, agent_id):
    return None

def update_task_status(task_id, status, result):
    return {"task_id": task_id, "status": status}

def get_planning_status():
    return {"active": 0, "completed": 0}