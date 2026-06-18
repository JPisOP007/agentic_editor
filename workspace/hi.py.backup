import tkinter as tk
from random import choice

class InsultGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Insult Generator")

        self.name_label = tk.Label(self.root, text="Enter your name:", font=("Arial", 14))
        self.name_label.pack(pady=10)

        self.name_entry = tk.Entry(self.root, font=("Arial", 14), width=30)
        self.name_entry.pack(pady=10)

        self.insult_button = tk.Button(self.root, text="Get Insult", command=self.get_insult, font=("Arial", 14), bg="blue", fg="white")
        self.insult_button.pack(pady=10)

        self.insult_label = tk.Label(self.root, text="", font=("Arial", 14), wraplength=400)
        self.insult_label.pack(pady=10)

        self.feature_button = tk.Button(self.root, text="Add Feature", command=self.add_feature, font=("Arial", 14), bg="green", fg="white")
        self.feature_button.pack(pady=10)

        self.feature_label = tk.Label(self.root, text="", font=("Arial", 14))
        self.feature_label.pack(pady=10)

    def get_insult(self):
        name = self.name_entry.get()
        insults = [
            f"{name}, you're so slow, you make sloths look like cheetahs!",
            f"{name}, your brain is so small, it could fit in a pea!",
            f"{name}, you're so ugly, you make onions cry!",
            f"{name}, your jokes are so bad, they're good!",
            f"{name}, you're so clumsy, you trip over air molecules!"
        ]
        insult = choice(insults)
        self.insult_label.config(text=insult)

    def add_feature(self):
        self.feature_label.config(text="New feature added: insult history")
        self.insult_history_button = tk.Button(self.root, text="Insult History", command=self.insult_history, font=("Arial", 14), bg="purple", fg="white")
        self.insult_history_button.pack(pady=10)

    def insult_history(self):
        self.history_label = tk.Label(self.root, text="Insult History:", font=("Arial", 14))
        self.history_label.pack(pady=10)
        self.history_text = tk.Text(self.root, font=("Arial", 14), width=40, height=10)
        self.history_text.pack(pady=10)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    gui = InsultGUI()
    gui.run()