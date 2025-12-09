# exam_results.py - Helper functions for exam results and tips
from datetime import datetime
from typing import Dict, List
from database import exam_results_collection
from gemini_client import call_llm_once

TIP_PROMPT = """
Based on the exam performance, generate personalized study tips.

Performance Summary:
- Total Questions: {total}
- Correct Answers: {correct}
- Wrong Answers: {wrong}
- Not Answered: {not_answered}
- Score Percentage: {score_percent}%
- Difficulty Level: {difficulty}
- Exam Type: {exam_type}
- Document: {doc_filename}

Generate 3-5 specific, actionable study tips to help improve performance. 
Focus on areas where the user struggled (wrong answers and not answered questions).
Make tips practical and encouraging.

Return ONLY a JSON array of tips, no extra text:
[
  "Tip 1 text here",
  "Tip 2 text here",
  "Tip 3 text here"
]
"""


def calculate_score(results: List[Dict]) -> Dict:
    """Calculate score from exam results."""
    total = len(results)
    if total == 0:
        return {
            "total": 0,
            "correct": 0,
            "wrong": 0,
            "not_answered": 0,
            "score_percent": 0,
        }
    
    correct = sum(1 for r in results if r.get("result") == "correct")
    wrong = sum(1 for r in results if r.get("result") == "wrong")
    not_answered = sum(1 for r in results if r.get("result") == "not answered")
    
    score_percent = round((correct / total) * 100, 2) if total > 0 else 0
    
    return {
        "total": total,
        "correct": correct,
        "wrong": wrong,
        "not_answered": not_answered,
        "score_percent": score_percent,
    }


def generate_tips(score_data: Dict, difficulty: str, exam_type: str, doc_filename: str) -> List[str]:
    """Generate personalized study tips based on performance."""
    try:
        prompt = TIP_PROMPT.format(
            total=score_data["total"],
            correct=score_data["correct"],
            wrong=score_data["wrong"],
            not_answered=score_data["not_answered"],
            score_percent=score_data["score_percent"],
            difficulty=difficulty,
            exam_type=exam_type,
            doc_filename=doc_filename,
        )
        
        raw = call_llm_once(prompt)
        
        # Try to parse JSON array
        import json
        import re
        
        # Try to extract JSON array
        match = re.search(r'\[[\s\S]*\]', raw)
        if match:
            tips = json.loads(match.group(0))
            if isinstance(tips, list):
                return tips
        
        # Fallback: split by lines or return default tips
        tips = [line.strip() for line in raw.split('\n') if line.strip() and line.strip().startswith('"')]
        if tips:
            return [tip.strip('"') for tip in tips[:5]]
        
        # Default tips if parsing fails
        return get_default_tips(score_data, difficulty)
        
    except Exception as e:
        print(f"Error generating tips: {e}")
        return get_default_tips(score_data, difficulty)


def get_default_tips(score_data: Dict, difficulty: str) -> List[str]:
    """Generate default tips based on score."""
    score_percent = score_data["score_percent"]
    tips = []
    
    if score_percent >= 80:
        tips.append("Excellent work! You have a strong understanding of the material.")
        tips.append("Try challenging yourself with harder difficulty levels.")
        tips.append("Review the explanations to deepen your understanding.")
    elif score_percent >= 60:
        tips.append("Good progress! You're on the right track.")
        tips.append("Review the questions you got wrong and their explanations.")
        tips.append("Try practicing more questions to improve your score.")
    elif score_percent >= 40:
        tips.append("Keep practicing! Review the document content again.")
        tips.append("Focus on understanding the concepts you got wrong.")
        tips.append("Try starting with easier difficulty and work your way up.")
    else:
        tips.append("Don't give up! Review the document thoroughly.")
        tips.append("Read through the notes and summary sections first.")
        tips.append("Start with easy difficulty questions to build confidence.")
        tips.append("Take your time to understand each concept before moving on.")
    
    if score_data["not_answered"] > 0:
        tips.append(f"Make sure to answer all {score_data['not_answered']} questions next time.")
    
    return tips


def save_exam_result(
    user_id: str,
    doc_id: str,
    doc_filename: str,
    exam_type: str,  # "mcq" or "fillups"
    difficulty: str,
    questions: List[Dict],
    results: List[Dict],
    score_data: Dict,
    tips: List[str],
) -> str:
    """Save exam result to database and return result_id."""
    result_doc = {
        "user_id": user_id,
        "doc_id": doc_id,
        "doc_filename": doc_filename,
        "exam_type": exam_type,
        "difficulty": difficulty,
        "questions": questions,
        "results": results,
        "score": score_data,
        "tips": tips,
        "created_at": datetime.utcnow(),
    }
    
    result = exam_results_collection.insert_one(result_doc)
    return str(result.inserted_id)


def get_user_exam_history(user_id: str, doc_id: str = None, exam_type: str = None):
    """Get exam history for a user, optionally filtered by doc_id and exam_type."""
    query = {"user_id": user_id}
    if doc_id:
        query["doc_id"] = doc_id
    if exam_type:
        query["exam_type"] = exam_type
    
    results = list(
        exam_results_collection.find(query)
        .sort("created_at", -1)
        .limit(100)  # Limit to last 100 results
    )
    
    # Convert ObjectId to string
    for result in results:
        result["_id"] = str(result["_id"])
        if "created_at" in result and isinstance(result["created_at"], datetime):
            result["created_at"] = result["created_at"].isoformat()
    
    return results

