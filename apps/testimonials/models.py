from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator


class Testimonial(models.Model):
    """A kind word from a client or colleague, shown on the home page."""
    name = models.CharField(max_length=80)
    role = models.CharField('Role / job title', max_length=100, blank=True)
    company = models.CharField(max_length=100, blank=True)
    quote = models.TextField(help_text='What they said. Two or three sentences read best.')
    rating = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    photo = models.ImageField(upload_to='testimonials/', blank=True, null=True, help_text='Optional square photo. Max 5 MB.')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='testimonials', help_text='Optional: the project this is about.')
    published = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', '-id']

    def __str__(self):
        return f'{self.name}: {self.quote[:40]}'

    @property
    def byline(self):
        return ', '.join(p for p in (self.role, self.company) if p)

    @property
    def initials(self):
        return ''.join(w[0] for w in self.name.split()[:2]).upper()
