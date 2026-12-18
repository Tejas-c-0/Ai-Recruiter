from api import exam,ai
import pytest

@pytest.mark.parametrize('role',exam.roles)
def test_grade(role):
 e=exam.generate(role,'mid')
 assert exam.grade(role,e,{'written':e['rubric'],'mcq':e['key']},3)['score']==100
 assert exam.grade(role,e,{},0)['score']==0
 with pytest.raises(ValueError): ai.Mark(score=101,reason='bad')

