import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from new_style.components import ModelCard


def test_list_title_and_badges_never_overlap_thumbnail():
    app = QApplication.instance() or QApplication([])
    card = ModelCard(dict(id=3, name='Test model', type='LORA', baseModel='Anima', main_tag='style'))
    card.setAttribute(Qt.WA_DontShowOnScreen)
    card.set_image(QPixmap(220, 180))
    card.show()
    card.set_display(240, True)
    card.resize(510, 108)
    app.processEvents()
    for label in (card.name_label, card.type_tag, card.base_tag, card.main_tag_label):
        assert label.x() > card.image_label.geometry().right()
    card.hide()
