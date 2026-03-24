-- =====================================================
-- AI Interview Coach - Database Schema
-- Database: interview_ai
-- =====================================================

-- Create database if not exists
CREATE DATABASE IF NOT EXISTS interview_ai;
USE interview_ai;

-- =====================================================
-- Interview Results Table
-- Stores complete analysis from each interview session
-- =====================================================

CREATE TABLE IF NOT EXISTS interview_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Interview Context
    question TEXT,
    transcript TEXT,
    duration_seconds INT DEFAULT 0,
    
    -- Speech Analysis (Verbal Communication)
    speech_wpm INT DEFAULT 0,
    speech_clarity VARCHAR(50),
    speech_fluency VARCHAR(50),
    speech_tone VARCHAR(50),
    speech_confidence VARCHAR(50),
    filler_count INT DEFAULT 0,
    filler_level VARCHAR(50),
    
    -- Video Analysis (Non-Verbal Communication)
    eye_contact_percentage INT DEFAULT 0,
    eye_contact_rating VARCHAR(50),
    most_common_expression VARCHAR(50),
    posture_rating VARCHAR(50),
    posture_score INT DEFAULT 0,
    multiple_persons INT DEFAULT 0,
    eyes_closed_count INT DEFAULT 0,
    
    -- Indexes for faster queries
    INDEX idx_created_at (created_at),
    INDEX idx_confidence (speech_confidence),
    INDEX idx_eye_contact (eye_contact_rating)
);

-- =====================================================
-- Interview Questions Table
-- Stores interview questions by category
-- =====================================================

CREATE TABLE IF NOT EXISTS interview_questions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category VARCHAR(100) NOT NULL,
    question TEXT NOT NULL,
    difficulty VARCHAR(20) DEFAULT 'Medium',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_category (category),
    INDEX idx_difficulty (difficulty)
);

-- Insert default interview questions
INSERT INTO interview_questions (category, question, difficulty) VALUES
-- Behavioral Questions
('Behavioral', 'Tell me about yourself and your background.', 'Easy'),
('Behavioral', 'What are your greatest strengths and weaknesses?', 'Medium'),
('Behavioral', 'Describe a challenging situation you faced and how you handled it.', 'Medium'),
('Behavioral', 'Tell me about a time you worked in a team.', 'Medium'),
('Behavioral', 'How do you handle stress and pressure?', 'Medium'),
('Behavioral', 'Describe a time when you had to meet a tight deadline.', 'Medium'),
('Behavioral', 'Tell me about a time you failed and what you learned from it.', 'Hard'),

-- Motivation Questions
('Motivation', 'Why do you want to work at this company?', 'Medium'),
('Motivation', 'Where do you see yourself in five years?', 'Medium'),
('Motivation', 'What motivates you?', 'Easy'),
('Motivation', 'Why should we hire you?', 'Medium'),
('Motivation', 'What are your career goals?', 'Easy'),

-- Technical/Problem-Solving Questions
('Problem-Solving', 'How would you approach a project with unclear requirements?', 'Hard'),
('Problem-Solving', 'Describe your problem-solving process.', 'Medium'),
('Problem-Solving', 'How do you prioritize tasks when everything seems urgent?', 'Medium'),

-- Situational Questions
('Situational', 'How would you handle a disagreement with a coworker?', 'Medium'),
('Situational', 'What would you do if you disagreed with your manager?', 'Hard'),
('Situational', 'How would you handle receiving negative feedback?', 'Medium'),

-- Closing Questions
('Closing', 'Do you have any questions for us?', 'Easy');

-- =====================================================
-- User Progress Table (Optional - for tracking improvement)
-- =====================================================

CREATE TABLE IF NOT EXISTS user_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP NULL,
    total_questions_answered INT DEFAULT 0,
    average_confidence_score INT DEFAULT 0,
    average_eye_contact INT DEFAULT 0,
    
    UNIQUE INDEX idx_session_id (session_id)
);

-- =====================================================
-- View for Interview Statistics
-- =====================================================

CREATE OR REPLACE VIEW interview_statistics AS
SELECT 
    DATE(created_at) as interview_date,
    COUNT(*) as total_interviews,
    AVG(speech_wpm) as avg_wpm,
    AVG(eye_contact_percentage) as avg_eye_contact,
    SUM(CASE WHEN speech_confidence = 'High' THEN 1 ELSE 0 END) as high_confidence_count,
    SUM(CASE WHEN speech_confidence = 'Low' THEN 1 ELSE 0 END) as low_confidence_count
FROM interview_results
GROUP BY DATE(created_at)
ORDER BY interview_date DESC;
