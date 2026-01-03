import tkinter as tk
from tkinter import ttk, messagebox
import xml.etree.ElementTree as ET
from typing import Dict, List, Tuple
import random

class OntologyParser:
    """Parse OWL ontology file and extract data"""
    
    def __init__(self, owl_file_path):
        self.tree = ET.parse(owl_file_path)
        self.root = self.tree.getroot()
        
        # Define namespaces
        self.ns = {
            'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
            'owl': 'http://www.w3.org/2002/07/owl#',
            'xsd': 'http://www.w3.org/2001/XMLSchema#',
            'rdfs': 'http://www.w3.org/2000/01/rdf-schema#',
            '': 'http://example.org/DTS_ontology.owl#'
        }
        
    def get_element_text(self, element, tag_name):
        """Get text from element with namespace handling"""
        for ns_prefix in ['', 'owl', 'rdf', 'rdfs']:
            if ns_prefix:
                ns_uri = self.ns.get(ns_prefix, '')
                result = element.find(f'{{{ns_uri}}}{tag_name}')
            else:
                result = element.find(tag_name)
            if result is not None:
                return result.text
        return None
    
    def get_formulas(self):
        """Extract all formulas from ontology"""
        formulas = {}
        
        # Find all formula individuals
        for individual in self.root.findall('.//owl:NamedIndividual', self.ns):
            about = individual.get(f'{{{self.ns["rdf"]}}}about')
            if not about:
                continue
            
            if 'formula' in about.lower():
                formula_id = about.split('#')[-1]
                formula_text = individual.find('.//hasFormulaText', self.ns)
                
                if formula_text is not None and formula_text.text:
                    formulas[formula_id] = formula_text.text
                    
        return formulas
    
    def get_problems(self):
        """Extract all problems from ontology"""
        problems = {}
        
        for individual in self.root.findall('.//owl:NamedIndividual', self.ns):
            about = individual.get(f'{{{self.ns["rdf"]}}}about')
            if not about:
                continue
            
            problem_ids = tuple([f'#P{i}' for i in range(1, 20)])
            if about.endswith(problem_ids):
                problem_id = about.split('#')[-1]
                
                # Get problem type
                prob_type = individual.find('.//rdf:type', self.ns)
                if prob_type is not None:
                    type_val = prob_type.get(f'{{{self.ns["rdf"]}}}resource', '')
                    if 'Distance' in type_val:
                        ptype = 'Distance'
                    elif 'Speed' in type_val:
                        ptype = 'Speed'
                    elif 'Time' in type_val:
                        ptype = 'Time'
                    else:
                        ptype = 'Unknown'
                else:
                    ptype = 'Unknown'
                
                problems[problem_id] = {
                    'type': ptype,
                    'known_quantities': [],
                    'unknown_quantity': None
                }
                
        return problems
    
    def get_questions(self):
        """Extract all questions with their hints from ontology"""
        questions = []
        
        for individual in self.root.findall('.//owl:NamedIndividual', self.ns):
            about = individual.get(f'{{{self.ns["rdf"]}}}about')
            if not about:
                continue
            
            # Check if this is a question (Q1, Q2, etc.)
            question_ids = tuple([f'#Q{i}' for i in range(1, 20)])
            if about.endswith(question_ids):
                question_id = about.split('#')[-1]
                
                # Get question type (Easy, Medium, Hard)
                q_type = individual.find('.//rdf:type', self.ns)
                difficulty = 'Easy'
                if q_type is not None:
                    type_val = q_type.get(f'{{{self.ns["rdf"]}}}resource', '')
                    if 'Easy' in type_val:
                        difficulty = 'Easy'
                    elif 'Medium' in type_val:
                        difficulty = 'Medium'
                    elif 'Hard' in type_val:
                        difficulty = 'Hard'
                
                # Extract question properties
                question_text = individual.find('.//hasQuestionText', self.ns)
                answer_value = individual.find('.//hasAnswerValue', self.ns)
                answer_unit = individual.find('.//hasAnswerUnitText', self.ns)
                worked_example = individual.find('.//hasWorkedExample', self.ns)
                
                # Get hints
                hints = []
                hint_refs = individual.findall('.//hasHint', self.ns)
                for hint_ref in hint_refs:
                    hint_id = hint_ref.get(f'{{{self.ns["rdf"]}}}resource')
                    if hint_id:
                        hint_id = hint_id.split('#')[-1]
                        hint_text = self.get_hint_text(hint_id)
                        if hint_text:
                            hints.append(hint_text)
                
                # Determine problem type from question text
                q_text = question_text.text if question_text is not None else ''
                q_text_lower = q_text.lower()
                if 'distance' in q_text_lower and '?' in q_text:
                    prob_type = 'Distance'
                elif 'speed' in q_text_lower and '?' in q_text:
                    prob_type = 'Speed'
                elif ('time' in q_text_lower or 'long' in q_text_lower) and '?' in q_text:
                    prob_type = 'Time'
                else:
                    prob_type = 'Unknown'
                
                # Extract numeric values from question text
                speed_val, distance_val, time_val = self.extract_values_from_text(q_text)
                
                question_data = {
                    'id': question_id,
                    'text': q_text,
                    'type': prob_type,
                    'difficulty': difficulty,
                    'answer': float(answer_value.text) if answer_value is not None else 0,
                    'unit': answer_unit.text if answer_unit is not None else '',
                    'hints': hints,
                    'worked_example': worked_example.text if worked_example is not None else ''
                }
                
                # Add known values
                if prob_type == 'Distance':
                    question_data['speed'] = speed_val
                    question_data['time'] = time_val
                elif prob_type == 'Speed':
                    question_data['distance'] = distance_val
                    question_data['time'] = time_val
                elif prob_type == 'Time':
                    question_data['distance'] = distance_val
                    question_data['speed'] = speed_val
                
                questions.append(question_data)
        
        return questions
    
    def extract_values_from_text(self, text):
        """Extract speed, distance, and time values from question text"""
        import re
        
        speed = None
        distance = None
        time = None
        
        # Look for patterns like "60 km/h", "150 km", "2 hours", "1.5 hours"
        speed_match = re.search(r'(\d+\.?\d*)\s*km/h', text)
        if speed_match:
            speed = float(speed_match.group(1))
        
        distance_match = re.search(r'(\d+\.?\d*)\s*km(?!/h)', text)
        if distance_match:
            distance = float(distance_match.group(1))
        
        time_match = re.search(r'(\d+\.?\d*)\s*hours?', text)
        if time_match:
            time = float(time_match.group(1))
        
        return speed, distance, time
    
    def get_hint_text(self, hint_id):
        """Get hint text for a specific hint ID"""
        for individual in self.root.findall('.//owl:NamedIndividual', self.ns):
            about = individual.get(f'{{{self.ns["rdf"]}}}about')
            if not about:
                continue
            
            if about.endswith(f'#{hint_id}'):
                hint_text = individual.find('.//hasHintText', self.ns)
                if hint_text is not None:
                    return hint_text.text
        return None

class DSTCalculator:
    def __init__(self, root, ontology_file_path='DTS_ontology.rdf'):
        self.root = root
        self.root.title("Distance-Speed-Time Learning Calculator")
        self.root.geometry("900x700")
        self.root.configure(bg='#f0f0f0')
        
        # Parse the ontology
        try:
            self.parser = OntologyParser(ontology_file_path)
            self.questions = self.parser.get_questions()
            self.formulas = self.parser.get_formulas()
        except FileNotFoundError:
            messagebox.showerror("Error", f"Ontology file '{ontology_file_path}' not found!\n\n"
                               "Please ensure the DTS_ontology.rdf file is in the same directory as this script.\n"
                               "The application also supports .owl files.")
            root.destroy()
            return
        except Exception as e:
            messagebox.showerror("Error", f"Error parsing ontology file:\n{str(e)}")
            root.destroy()
            return
        
        self.current_question = None
        self.current_hint_level = 0
        
        # Create main container
        main_frame = tk.Frame(root, bg='#f0f0f0')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Title
        title_label = tk.Label(main_frame, text="Distance-Speed-Time Calculator", 
                               font=('Arial', 24, 'bold'), bg='#f0f0f0', fg='#2c3e50')
        title_label.pack(pady=(0, 20))
        
        # Status bar showing data source
        status_label = tk.Label(main_frame, 
                               text=f"✓ Loaded {len(self.questions)} questions from ontology", 
                               font=('Arial', 9), bg='#f0f0f0', fg='#27ae60')
        status_label.pack()
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Calculator Tab
        self.calc_frame = tk.Frame(self.notebook, bg='#f0f0f0')
        self.notebook.add(self.calc_frame, text='Calculator Mode')
        self.create_calculator_tab()
        
        # Practice Tab
        self.practice_frame = tk.Frame(self.notebook, bg='#f0f0f0')
        self.notebook.add(self.practice_frame, text='Practice Mode')
        self.create_practice_tab()
        
        # Formulas Tab
        self.formula_frame = tk.Frame(self.notebook, bg='#f0f0f0')
        self.notebook.add(self.formula_frame, text='Formulas')
        self.create_formula_tab()
        
    def create_calculator_tab(self):
        """Create the calculator mode interface"""
        # Instructions
        inst_frame = tk.Frame(self.calc_frame, bg='#e8f4f8', relief=tk.RIDGE, bd=2)
        inst_frame.pack(fill=tk.X, padx=10, pady=10)
        
        inst_label = tk.Label(inst_frame, text="📚 Enter any two values to calculate the third!",
                             font=('Arial', 12, 'bold'), bg='#e8f4f8', fg='#2980b9')
        inst_label.pack(pady=10)
        
        # Input frame
        input_frame = tk.Frame(self.calc_frame, bg='#f0f0f0')
        input_frame.pack(pady=20)
        
        # Distance input
        tk.Label(input_frame, text="Distance (km):", font=('Arial', 12), 
                bg='#f0f0f0').grid(row=0, column=0, sticky='e', padx=10, pady=10)
        self.distance_var = tk.StringVar()
        self.distance_entry = tk.Entry(input_frame, textvariable=self.distance_var,
                                      font=('Arial', 12), width=15)
        self.distance_entry.grid(row=0, column=1, padx=10, pady=10)
        
        # Speed input
        tk.Label(input_frame, text="Speed (km/h):", font=('Arial', 12),
                bg='#f0f0f0').grid(row=1, column=0, sticky='e', padx=10, pady=10)
        self.speed_var = tk.StringVar()
        self.speed_entry = tk.Entry(input_frame, textvariable=self.speed_var,
                                    font=('Arial', 12), width=15)
        self.speed_entry.grid(row=1, column=1, padx=10, pady=10)
        
        # Time input
        tk.Label(input_frame, text="Time (hours):", font=('Arial', 12),
                bg='#f0f0f0').grid(row=2, column=0, sticky='e', padx=10, pady=10)
        self.time_var = tk.StringVar()
        self.time_entry = tk.Entry(input_frame, textvariable=self.time_var,
                                   font=('Arial', 12), width=15)
        self.time_entry.grid(row=2, column=1, padx=10, pady=10)
        
        # Buttons
        button_frame = tk.Frame(self.calc_frame, bg='#f0f0f0')
        button_frame.pack(pady=10)
        
        calc_btn = tk.Button(button_frame, text="Calculate", command=self.calculate,
                            font=('Arial', 12, 'bold'), bg='#27ae60', fg='white',
                            padx=20, pady=10, cursor='hand2')
        calc_btn.grid(row=0, column=0, padx=10)
        
        clear_btn = tk.Button(button_frame, text="Clear", command=self.clear_calculator,
                             font=('Arial', 12), bg='#e74c3c', fg='white',
                             padx=20, pady=10, cursor='hand2')
        clear_btn.grid(row=0, column=1, padx=10)
        
        # Result frame
        result_frame = tk.Frame(self.calc_frame, bg='#f0f0f0')
        result_frame.pack(pady=20)
        
        self.result_label = tk.Label(result_frame, text="", font=('Arial', 14, 'bold'),
                                     bg='#f0f0f0', fg='#27ae60')
        self.result_label.pack()
        
        self.formula_label = tk.Label(result_frame, text="", font=('Arial', 11),
                                      bg='#f0f0f0', fg='#7f8c8d')
        self.formula_label.pack(pady=5)
        
    def create_practice_tab(self):
        """Create the practice mode interface"""
        # Difficulty selector
        diff_frame = tk.Frame(self.practice_frame, bg='#f0f0f0')
        diff_frame.pack(pady=10)
        
        tk.Label(diff_frame, text="Select Difficulty:", font=('Arial', 12, 'bold'),
                bg='#f0f0f0').grid(row=0, column=0, padx=10)
        
        self.difficulty_var = tk.StringVar(value='Easy')
        difficulties = ['Easy', 'Medium', 'Hard']
        
        for i, diff in enumerate(difficulties):
            tk.Radiobutton(diff_frame, text=diff, variable=self.difficulty_var,
                          value=diff, font=('Arial', 11), bg='#f0f0f0',
                          command=self.reset_practice).grid(row=0, column=i+1, padx=5)
        
        # Problem type selector
        type_frame = tk.Frame(self.practice_frame, bg='#f0f0f0')
        type_frame.pack(pady=10)
        
        tk.Label(type_frame, text="Problem Type:", font=('Arial', 12, 'bold'),
                bg='#f0f0f0').grid(row=0, column=0, padx=10)
        
        self.problem_type_var = tk.StringVar(value='All')
        problem_types = ['All', 'Distance', 'Speed', 'Time']
        
        for i, ptype in enumerate(problem_types):
            tk.Radiobutton(type_frame, text=ptype, variable=self.problem_type_var,
                          value=ptype, font=('Arial', 11), bg='#f0f0f0',
                          command=self.reset_practice).grid(row=0, column=i+1, padx=5)
        
        # New question button
        new_q_btn = tk.Button(self.practice_frame, text="🎲 New Question",
                             command=self.load_new_question, font=('Arial', 12, 'bold'),
                             bg='#3498db', fg='white', padx=20, pady=10, cursor='hand2')
        new_q_btn.pack(pady=10)
        
        # Question display
        self.question_frame = tk.Frame(self.practice_frame, bg='#fff9e6',
                                       relief=tk.RIDGE, bd=2)
        self.question_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        self.question_label = tk.Label(self.question_frame, text="Click 'New Question' to start!",
                                       font=('Arial', 13), bg='#fff9e6', wraplength=700,
                                       justify=tk.LEFT)
        self.question_label.pack(pady=20, padx=20)
        
        # Answer frame
        answer_frame = tk.Frame(self.practice_frame, bg='#f0f0f0')
        answer_frame.pack(pady=10)
        
        tk.Label(answer_frame, text="Your Answer:", font=('Arial', 12),
                bg='#f0f0f0').grid(row=0, column=0, padx=10)
        
        self.answer_var = tk.StringVar()
        self.answer_entry = tk.Entry(answer_frame, textvariable=self.answer_var,
                                     font=('Arial', 12), width=15)
        self.answer_entry.grid(row=0, column=1, padx=10)
        
        check_btn = tk.Button(answer_frame, text="Check Answer",
                             command=self.check_answer, font=('Arial', 11, 'bold'),
                             bg='#27ae60', fg='white', padx=15, pady=5, cursor='hand2')
        check_btn.grid(row=0, column=2, padx=10)
        
        # Hint buttons
        hint_frame = tk.Frame(self.practice_frame, bg='#f0f0f0')
        hint_frame.pack(pady=10)
        
        self.hint_btn = tk.Button(hint_frame, text="💡 Get Hint",
                                  command=self.show_hint, font=('Arial', 11),
                                  bg='#f39c12', fg='white', padx=15, pady=5,
                                  cursor='hand2', state=tk.DISABLED)
        self.hint_btn.grid(row=0, column=0, padx=5)
        
        self.example_btn = tk.Button(hint_frame, text="📖 Show Worked Example",
                                     command=self.show_example, font=('Arial', 11),
                                     bg='#9b59b6', fg='white', padx=15, pady=5,
                                     cursor='hand2', state=tk.DISABLED)
        self.example_btn.grid(row=0, column=1, padx=5)
        
        # Feedback frame
        self.feedback_frame = tk.Frame(self.practice_frame, bg='#f0f0f0')
        self.feedback_frame.pack(pady=10, fill=tk.X, padx=20)
        
        self.feedback_label = tk.Label(self.feedback_frame, text="",
                                       font=('Arial', 12), bg='#f0f0f0',
                                       wraplength=700, justify=tk.LEFT)
        self.feedback_label.pack()
        
    def create_formula_tab(self):
        """Create the formulas reference tab"""
        # Title
        tk.Label(self.formula_frame, text="Distance-Speed-Time Formulas",
                font=('Arial', 18, 'bold'), bg='#f0f0f0', fg='#2c3e50').pack(pady=20)
        
        # Extract formulas from ontology
        formula_configs = []
        colors = ['#e8f8f5', '#fef5e7', '#f4ecf7']
        icons = ['📏', '⚡', '⏰']
        color_idx = 0
        
        # Map formula IDs to display info
        formula_order = ['distance_formula', 'speed_formula', 'time_formula']
        
        for formula_id in formula_order:
            if formula_id in self.formulas:
                formula_text = self.formulas[formula_id]
                
                # Determine formula type and generate example
                if 'distance' in formula_id:
                    title = f'{icons[0]} Distance Formula'
                    example = self.generate_example('Distance')
                elif 'speed' in formula_id:
                    title = f'{icons[1]} Speed Formula'
                    example = self.generate_example('Speed')
                elif 'time' in formula_id:
                    title = f'{icons[2]} Time Formula'
                    example = self.generate_example('Time')
                else:
                    title = f'{icons[color_idx]} Formula'
                    example = 'Example not available'
                
                # Format formula text (clean up encoding issues)
                formula_text = formula_text.replace('Ã—', '×').replace('Ã·', '÷')
                
                formula_configs.append({
                    'title': title,
                    'formula': formula_text.capitalize(),
                    'example': example,
                    'color': colors[color_idx]
                })
                color_idx = (color_idx + 1) % len(colors)
        
        # Create formula cards
        for formula_info in formula_configs:
            card = tk.Frame(self.formula_frame, bg=formula_info['color'],
                           relief=tk.RAISED, bd=3)
            card.pack(fill=tk.X, padx=40, pady=15)
            
            tk.Label(card, text=formula_info['title'], font=('Arial', 14, 'bold'),
                    bg=formula_info['color']).pack(pady=(10, 5))
            
            tk.Label(card, text=formula_info['formula'], font=('Arial', 13, 'bold'),
                    bg=formula_info['color'], fg='#c0392b').pack(pady=5)
            
            tk.Label(card, text=formula_info['example'], font=('Arial', 11),
                    bg=formula_info['color'], justify=tk.LEFT).pack(pady=(5, 10), padx=20)
        
        # Triangle diagram explanation
        tip_frame = tk.Frame(self.formula_frame, bg='#d6eaf8', relief=tk.RIDGE, bd=2)
        tip_frame.pack(fill=tk.X, padx=40, pady=20)
        
        tk.Label(tip_frame, text="💡 Memory Tip: Use the DST Triangle!",
                font=('Arial', 12, 'bold'), bg='#d6eaf8').pack(pady=10)
        
        tk.Label(tip_frame, text="Cover what you want to find:\n" +
                "• Cover D → D = S × T\n" +
                "• Cover S → S = D ÷ T\n" +
                "• Cover T → T = D ÷ S",
                font=('Arial', 11), bg='#d6eaf8', justify=tk.LEFT).pack(pady=(0, 10))
    
    def generate_example(self, formula_type):
        """Generate example for a formula type based on questions in ontology"""
        # Find a simple question of this type from ontology
        matching_questions = [q for q in self.questions if q['type'] == formula_type and q['difficulty'] == 'Easy']
        
        if matching_questions:
            q = matching_questions[0]
            
            if formula_type == 'Distance':
                speed = q.get('speed', 60)
                time = q.get('time', 2)
                answer = q['answer']
                return f"If a vehicle travels at {speed} km/h for {time} hours:\nDistance = {speed} × {time} = {answer} km"
            
            elif formula_type == 'Speed':
                distance = q.get('distance', 150)
                time = q.get('time', 3)
                answer = q['answer']
                return f"If you travel {distance} km in {time} hours:\nSpeed = {distance} ÷ {time} = {answer} km/h"
            
            elif formula_type == 'Time':
                distance = q.get('distance', 90)
                speed = q.get('speed', 45)
                answer = q['answer']
                return f"To travel {distance} km at {speed} km/h:\nTime = {distance} ÷ {speed} = {answer} hours"
        
        # Fallback examples if no questions found
        if formula_type == 'Distance':
            return "If a car travels at 60 km/h for 2 hours:\nDistance = 60 × 2 = 120 km"
        elif formula_type == 'Speed':
            return "If you travel 150 km in 3 hours:\nSpeed = 150 ÷ 3 = 50 km/h"
        else:
            return "To travel 90 km at 45 km/h:\nTime = 90 ÷ 45 = 2 hours"
    
    def calculate(self):
        """Calculate the missing value"""
        try:
            d = self.distance_var.get()
            s = self.speed_var.get()
            t = self.time_var.get()
            
            # Count how many values are provided
            values_provided = sum([bool(d), bool(s), bool(t)])
            
            if values_provided != 2:
                messagebox.showwarning("Input Error",
                                      "Please enter exactly TWO values to calculate the third!")
                return
            
            # Calculate missing value
            if not d:  # Calculate distance
                speed = float(s)
                time = float(t)
                distance = speed * time
                self.distance_var.set(f"{distance:.2f}")
                self.result_label.config(text=f"✓ Distance = {distance:.2f} km")
                self.formula_label.config(text=f"Formula used: Distance = Speed × Time = {speed} × {time}")
                
            elif not s:  # Calculate speed
                distance = float(d)
                time = float(t)
                speed = distance / time
                self.speed_var.set(f"{speed:.2f}")
                self.result_label.config(text=f"✓ Speed = {speed:.2f} km/h")
                self.formula_label.config(text=f"Formula used: Speed = Distance ÷ Time = {distance} ÷ {time}")
                
            elif not t:  # Calculate time
                distance = float(d)
                speed = float(s)
                time = distance / speed
                self.time_var.set(f"{time:.2f}")
                self.result_label.config(text=f"✓ Time = {time:.2f} hours")
                self.formula_label.config(text=f"Formula used: Time = Distance ÷ Speed = {distance} ÷ {speed}")
                
        except ValueError:
            messagebox.showerror("Input Error", "Please enter valid numbers!")
        except ZeroDivisionError:
            messagebox.showerror("Math Error", "Cannot divide by zero!")
    
    def clear_calculator(self):
        """Clear all calculator inputs"""
        self.distance_var.set("")
        self.speed_var.set("")
        self.time_var.set("")
        self.result_label.config(text="")
        self.formula_label.config(text="")
    
    def reset_practice(self):
        """Reset practice mode"""
        self.current_question = None
        self.current_hint_level = 0
        self.question_label.config(text="Click 'New Question' to start!")
        self.answer_var.set("")
        self.feedback_label.config(text="")
        self.hint_btn.config(state=tk.DISABLED)
        self.example_btn.config(state=tk.DISABLED)
    
    def load_new_question(self):
        """Load a new practice question"""
        # Filter questions by difficulty and type
        filtered = [q for q in self.questions 
                   if q['difficulty'] == self.difficulty_var.get() and
                   (self.problem_type_var.get() == 'All' or 
                    q['type'] == self.problem_type_var.get())]
        
        if not filtered:
            messagebox.showinfo("No Questions", 
                               "No questions available for this combination!")
            return
        
        self.current_question = random.choice(filtered)
        self.current_hint_level = 0
        self.answer_var.set("")
        self.feedback_label.config(text="")
        
        # Display question
        question_text = f"❓ {self.current_question['text']}\n\n"
        question_text += f"Difficulty: {self.current_question['difficulty']} | "
        question_text += f"Find: {self.current_question['type']}"
        
        self.question_label.config(text=question_text)
        self.hint_btn.config(state=tk.NORMAL)
        self.example_btn.config(state=tk.NORMAL)
    
    def check_answer(self):
        """Check the student's answer"""
        if not self.current_question:
            messagebox.showwarning("No Question", "Please load a question first!")
            return
        
        try:
            user_answer = float(self.answer_var.get())
            correct_answer = self.current_question['answer']
            
            # Allow small margin of error
            if abs(user_answer - correct_answer) < 0.01:
                self.feedback_label.config(
                    text=f"🎉 Correct! The answer is {correct_answer} {self.current_question['unit']}",
                    fg='#27ae60'
                )
                messagebox.showinfo("Correct!", 
                                   "Well done! You got it right! 🎉\n\n" +
                                   "Click 'New Question' to try another one.")
            else:
                self.feedback_label.config(
                    text=f"❌ Not quite right. Try again or use a hint!",
                    fg='#e74c3c'
                )
                
        except ValueError:
            messagebox.showerror("Input Error", "Please enter a valid number!")
    
    def show_hint(self):
        """Show progressive hints"""
        if not self.current_question:
            return
        
        hints = self.current_question['hints']
        
        if self.current_hint_level < len(hints):
            hint_text = f"💡 Hint {self.current_hint_level + 1}:\n\n"
            hint_text += hints[self.current_hint_level]
            
            self.feedback_label.config(text=hint_text, fg='#f39c12')
            self.current_hint_level += 1
        else:
            self.feedback_label.config(
                text="💡 No more hints! Try the worked example or make your best guess.",
                fg='#f39c12'
            )
    
    def show_example(self):
        """Show the worked example"""
        if not self.current_question:
            return
        
        example_text = "📖 Worked Example:\n\n" + self.current_question['worked_example']
        
        # Create popup window for worked example
        popup = tk.Toplevel(self.root)
        popup.title("Worked Example")
        popup.geometry("500x300")
        popup.configure(bg='#f9f9f9')
        
        frame = tk.Frame(popup, bg='#f9f9f9')
        frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        tk.Label(frame, text=example_text, font=('Arial', 11),
                bg='#f9f9f9', justify=tk.LEFT, wraplength=450).pack()
        
        tk.Button(frame, text="Close", command=popup.destroy,
                 font=('Arial', 11), bg='#3498db', fg='white',
                 padx=20, pady=5, cursor='hand2').pack(pady=20)

# Run the application
if __name__ == "__main__":
    root = tk.Tk()
    app = DSTCalculator(root)
    root.mainloop()