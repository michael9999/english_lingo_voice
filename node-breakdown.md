Nodes

# read all config info

	- read all config from json document see /lingoflow/exercises/english/french/test_cinema/speaking/a1/6eme/future_continuous/conversation-speaking-a1-6eme-speaking-1.json to see all fields to addsI to state

# Greet student

	- check “ai_instructions" -> “greeting” for anything specific to add or omit from the greeting
	- check “ai_instructions" -> “presentation” for anything specific to add or omit from the presentation of the exercise
(action)
	Greet student and explain exercise

# Ask questions

	- check “ai_instructions" -> “question_specific_instructions” for anything specific to each question

(conditional edge)
	- check if user has responded
		- if yes, go to “Process Response” node
		- if no, go to “No response received” node


# Process Response
		
	- check “ai_instructions" -> “process_user_answer_instructions” and apply to answer provided
	- assess the answer bearing in mind the “process_user_answer_instructions”
		- categorise the answer using “categories of response” (see below) hardcoded for all speaking exercises
	- give final score for answer (category 1 = 0, category 2 = 0.5, category 3 = 1) add an extra point if the user gets the extension question right as well
	- save score to state

Categories of response: 

1. complete misunderstanding (answer is not relevant, bares not relation to the question asked)

	repeat more slowly x2 attempts
	ask “would you like me repeat the question in French” then ask question in French but revert to English straight after
		this is noted
	
	if 3 questions are answered with a complete misunderstand then direct them to theory section for that exercise (this is a webpage)

2. some grammar/tense wrong or word order is wrong, missing words

	repeat their answer but correct it (emphasise corrected section of sentence), put corrected answer on screen

3. faultless response
	
	ask extension question from the level above (give breakdown of levels) using same topic
	
	process response again, if correct give praise ex: “you’re doing great”
	
Continue to next question

# End of exercise

Give user final score and make encouraging comment.

# save score to database (just a stub with a printout for the moment)

