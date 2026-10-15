"""
Utility functions for string comparison and normalization.
Used for validating student answers in spelling exercises.
"""

def normalize_string(text: str) -> str:
    """
    Normalize a string for comparison.
    - Removes leading/trailing whitespace
    - Converts to lowercase
    - Removes extra internal spaces
    - Removes common punctuation at the end
    """
    if not text:
        return ""
    
    # Convert to lowercase and strip
    normalized = text.lower().strip()
    
    # Remove extra internal spaces
    normalized = " ".join(normalized.split())
    
    # Remove trailing punctuation that might not be critical
    normalized = normalized.rstrip(".!?,:;")
    
    return normalized


def compare_answers(student_answer: str, correct_answer: str, tolerance: str = "strict") -> dict:
    """
    Compare student answer with correct answer.
    
    Args:
        student_answer: The answer provided by the student
        correct_answer: The expected correct answer
        tolerance: "strict" for exact match, "spelling" for spelling exercises (case/punctuation insensitive)
    
    Returns:
        dict with 'is_correct' (bool) and 'normalized_student' and 'normalized_correct'
    """
    if tolerance == "spelling":
        norm_student = normalize_string(student_answer)
        norm_correct = normalize_string(correct_answer)
        
        return {
            "is_correct": norm_student == norm_correct,
            "normalized_student": norm_student,
            "normalized_correct": norm_correct,
            "match_type": "normalized"
        }
    else:
        # Strict comparison
        return {
            "is_correct": student_answer.strip() == correct_answer.strip(),
            "normalized_student": student_answer.strip(),
            "normalized_correct": correct_answer.strip(),
            "match_type": "strict"
        }


def should_override_ai_correction(student_answer: str, correct_answer: str, ai_correction: str) -> bool:
    """
    Determine if we should override the AI's correction based on normalized comparison.
    This is useful when AI marks a spelling answer as incorrect but the normalized comparison shows it's correct.
    
    Returns True if AI marked as 'incorrect' but normalized comparison shows it's correct.
    """
    if ai_correction.lower() == "incorrect":
        comparison = compare_answers(student_answer, correct_answer, tolerance="spelling")
        if comparison["is_correct"]:
            return True
    return False