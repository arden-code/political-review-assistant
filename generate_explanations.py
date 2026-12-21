import json
import sys
from pathlib import Path

from choice_notes import NOTES as CHOICE_NOTES
from judgment_notes import NOTES as JUDGMENT_NOTES


def make_explanation(question):
    if question['kind'] == '判断题':
        if question['options'][question['answer'][0]] == '对':
            return ''
        return JUDGMENT_NOTES[question['id']]
    return CHOICE_NOTES[question['id']]


def main(path):
    file = Path(path)
    questions = json.loads(file.read_text(encoding='utf-8'))
    for question in questions:
        question['explanation'] = make_explanation(question)
    file.write_text(json.dumps(questions, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Updated {len(questions)} questions.')


if __name__ == '__main__':
    main(sys.argv[1])
