import math

from textwrap import dedent
from traitlets import Enum, Float

from .base import BasePlugin
from typing import Optional


class LateSubmissionPlugin(BasePlugin):
    """Predefined methods for assigning penalties for late submission"""

    penalty_method = Enum(
        ('none', 'zero', 'percent_per_day', 'percent_per_hour'),
        default_value='none',
        help=dedent(
            """
            The method for assigning late submission penalties:
                'none': do nothing (no penalty assigned)
                'zero': assign an overall score of zero (penalty = score)
                'percent_per_day': for each day (or part of a day) that the submission
                    is late, penalize `penalty_percent` percent
                'percent_per_hour': the same for each hour (or part of an hour)
            """
        ),
    ).tag(config=True)

    penalty_percent = Float(
        10.0,
        help=dedent(
            """
            The percentage penalized for each day (or hour) late, with the
            'percent_per_day' and 'percent_per_hour' methods.
            """
        ),
    ).tag(config=True)

    grace_period = Float(
        0.0,
        help=dedent(
            """
            A number of seconds after the due date during which a submission is
            not penalized. For longer delays the grace period is subtracted from
            the time late before the penalty is computed. It applies to all methods.
            """
        ),
    ).tag(config=True)

    max_penalty_percent = Float(
        100.0,
        help=dedent(
            """
            The largest percentage that can be penalized with the 'percent_per_day'
            and 'percent_per_hour' methods.
            """
        ),
    ).tag(config=True)

    penalty_base = Enum(
        ('score', 'max_score'),
        default_value='score',
        help=dedent(
            """
            What the penalty percentage is a percentage of: 'score' (what the student
            obtained) or 'max_score' (the points of the notebook).
            """
        ),
    ).tag(config=True)

    def late_submission_penalty(
        self,
        student_id: str,
        score: float,
        total_seconds_late: float,
        max_score: Optional[float] = None
    ) -> Optional[float]:
        """
        Return the late submission penalty based on the predefined method.

        Parameters
        ----------
        student_id:
            The unique id of the student
        score:
            The score the student obtained for the submitted notebook
        total_seconds_late:
            The total number of seconds the submitted notebook was late
        max_score:
            The maximum score of the notebook (optional: plugins written for
            earlier versions of nbgrader are not given it)

        Returns
        -------
        penalty : float OR None
            The assigned penalty score (None for no assigned penalty)
        """
        self.log.info("Using late submission penalty method: {}".format(self.penalty_method))
        if self.penalty_method == 'none':
            return None

        seconds_late = total_seconds_late - self.grace_period
        if seconds_late <= 0:
            return None

        if self.penalty_method == 'zero':
            if total_seconds_late == 0:
                self.log.error("Assigning a penalty to a notebook that was not submitted late.")
            return score

        period = 86400 if self.penalty_method == 'percent_per_day' else 3600
        periods = math.ceil(seconds_late / period)
        percent = min(self.penalty_percent * periods, self.max_penalty_percent)
        base = score
        if self.penalty_base == 'max_score':
            if max_score is None:
                self.log.warning("The maximum score is not known: using the score as the base of the penalty")
            else:
                base = max_score
        return base * percent / 100.0
