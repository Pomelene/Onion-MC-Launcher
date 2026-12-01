"""Local, interruptible control motion on a stable page and sidebar layout."""
from PySide6.QtCore import QObject, QEvent, Qt, QPoint, QPointF, QRectF, QTimer, QVariantAnimation, QEasingCurve, QAbstractAnimation
from PySide6.QtGui import QColor, QPainter, QFontMetrics, QPen, QLinearGradient
from PySide6.QtWidgets import QWidget, QPushButton, QStyle, QStyleOption, QStyleOptionButton, QStylePainter
from .theme import config_for,paint_color,palette_for,surface_opacity,effective_accent,corner,text_size,row_height,preference,appearance_values


HOVER_DURATION = 140
PRESS_DURATION = 150


def smooth_curve():
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(QPointF(.22, 1.0), QPointF(.36, 1.0), QPointF(1, 1))
    return curve


def motion_enabled(widget):
    config = config_for(widget)
    return (bool(config.get('ui_animations',True)) and int(preference(config,'animation_duration',200))>0) if config else True


class SelectionRail(QObject):
    """One background capsule; its leading edge moves before its trailing edge.

    Rectangles stay in floating point and are painted behind stable buttons.
    Layout measurement never animates; only an actual selection change does.
    """
    EDGE_DURATION = 150
    TRAILING_DELAY = 100

    def __init__(self, sidebar):
        super().__init__(sidebar)
        self.sidebar = sidebar
        self.item = None
        self.rect = QRectF()
        self.destination = QRectF()
        self.initial = QRectF()
        self.visible = False
        self.trailing_top = False
        self.curve = smooth_curve()
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(self.EDGE_DURATION + self.TRAILING_DELAY)
        self.animation.setEasingCurve(QEasingCurve.Type.Linear)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(float(self.animation.duration()))
        self.animation.valueChanged.connect(self._advance)
        self.animation.finished.connect(self._finish)
        self.measure_timer = QTimer(self)
        self.measure_timer.setSingleShot(True)
        self.measure_timer.timeout.connect(self._remeasure)
        sidebar.installEventFilter(self)

    @property
    def running(self):
        return self.animation.state() == QAbstractAnimation.State.Running

    def _target_rect(self):
        from shiboken6 import isValid
        if self.item is None or not isValid(self.item) or self.item.isHidden():
            return QRectF()
        point = self.item.mapTo(self.sidebar, QPoint(10, 2))
        return QRectF(point.x(), point.y(), self.item.width()-20, self.item.height()-4)

    def select(self, item, animate=True):
        self.item = item
        self.sidebar.layout().activate()
        target = self._target_rect()
        if target.isEmpty():
            self.animation.stop()
            self.visible = False
            self.sidebar.update()
            return
        # Repeated clicks or layout notifications cannot restart a live capsule.
        if self.visible and target == self.destination:
            return
        self.animation.stop()
        self.initial = QRectF(self.rect)
        self.destination = target
        if animate and self.visible and self.sidebar.isVisible() and motion_enabled(self.sidebar):
            duration=int(preference(config_for(self.sidebar),'animation_duration',200))
            self.EDGE_DURATION=max(1,round(duration*.75));self.TRAILING_DELAY=round(duration*.5)
            self.animation.setDuration(self.EDGE_DURATION+self.TRAILING_DELAY)
            self.animation.setEndValue(float(self.animation.duration()))
            self.trailing_top = target.top() > self.rect.top()
            self.animation.start()
        else:
            self._finish()
        self.visible = True
        self.sidebar.update()

    def _edge(self, start, end, elapsed, delay=0):
        progress = max(0.0, min(1.0, (elapsed-delay)/self.EDGE_DURATION))
        return start + (end-start)*self.curve.valueForProgress(progress)

    def _advance(self, elapsed):
        top_delay = self.TRAILING_DELAY if self.trailing_top else 0
        bottom_delay = 0 if self.trailing_top else self.TRAILING_DELAY
        left = self._edge(self.initial.left(), self.destination.left(), elapsed)
        right = self._edge(self.initial.right(), self.destination.right(), elapsed)
        top = self._edge(self.initial.top(), self.destination.top(), elapsed, top_delay)
        bottom = self._edge(self.initial.bottom(), self.destination.bottom(), elapsed, bottom_delay)
        self.rect = QRectF(QPointF(left, top), QPointF(right, bottom))
        self.sidebar.update()

    def _finish(self):
        self.rect = QRectF(self.destination)
        self.sidebar.update()

    def _remeasure(self):
        target = self._target_rect()
        if target.isEmpty():
            self.animation.stop()
            self.visible = False
        elif target != self.destination:
            self.animation.stop()
            self.destination = target
            self._finish()
        self.sidebar.update()

    def settle_motion(self):
        self.animation.stop()
        self._remeasure()
        self._finish()

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self.measure_timer.start(0)
        elif event.type() == QEvent.Type.Hide:
            self.animation.stop()
            self._finish()
        return False


class NavigationSurface(QWidget):
    """Paint the capsule below native navigation children, without an overlay."""
    def __init__(self):
        super().__init__()
        self.selection = SelectionRail(self)

    def paintEvent(self, event):
        painter = QPainter(self)
        option = QStyleOption()
        option.initFrom(self)
        self.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget, option, painter, self)
        if self.selection.visible:
            config = config_for(self)
            factor = surface_opacity(config)
            accent = QColor(effective_accent(config or {}))
            dark = appearance_values(config)['color_mode'] == 'dark'
            fill = QColor(accent)
            fill.setAlpha(round((38 if dark else 34)*factor))
            rim = QColor(accent)
            rim.setAlpha(round((48 if dark else 56)*factor))
            radius = corner(self, 8)
            rect = QRectF(self.selection.rect).adjusted(.5, .5, -.5, -.5)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(rim, 1))
            painter.setBrush(fill)
            painter.drawRoundedRect(rect, radius, radius)
            pill_h = min(16.0, max(10.0, rect.height() - 20.0))
            pill = QRectF(rect.left() + 2.0, rect.center().y() - pill_h / 2.0, 2.5, pill_h)
            indicator = QColor(accent)
            indicator.setAlpha(round(220 * factor))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(indicator)
            painter.drawRoundedRect(pill, 1.25, 1.25)
        painter.end()


class MotionButton(QPushButton):
    """Native button semantics with painted hover and press feedback."""
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self.setProperty('animated', True)
        self.hover_amount = 0.0
        self.press_amount = 0.0
        self.hover_animation = self._animation(HOVER_DURATION, self._hover)
        self.press_animation = self._animation(PRESS_DURATION, self._press)
        self.pressed.connect(lambda: self._start(self.press_animation, self.press_amount, 1.0))
        self.released.connect(lambda: self._start(self.press_animation, self.press_amount, 0.0))

    def _animation(self, duration, callback):
        animation = QVariantAnimation(self)
        animation.setDuration(duration)
        animation.setEasingCurve(smooth_curve())
        animation.valueChanged.connect(callback)
        return animation

    def _hover(self, value):
        self.hover_amount = float(value)
        self.update()

    def _press(self, value):
        self.press_amount = float(value)
        self.update()

    def _start(self, animation, current, target):
        animation.stop()
        if not motion_enabled(self):
            if animation is self.hover_animation:
                self._hover(target)
            else:
                self._press(target)
            return
        animation.setDuration(max(1,round(int(preference(config_for(self),'animation_duration',200))*.75)))
        animation.setStartValue(current)
        animation.setEndValue(target)
        animation.start()

    def enterEvent(self, event):
        self._start(self.hover_animation, self.hover_amount, 1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._start(self.hover_animation, self.hover_amount, 0.0)
        super().leaveEvent(event)

    def settle_motion(self):
        self.hover_animation.stop()
        self.press_animation.stop()
        self._hover(float(self.underMouse()))
        self._press(float(self.isDown()))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange and not self.isEnabled():
            self.hover_animation.stop()
            self.press_animation.stop()
            self._hover(0.0)
            self._press(0.0)

    def paintEvent(self, event):
        role=self.property('role')
        glyph=self.property('onionGlyph')
        if glyph:
            if not self.isEnabled():color=paint_color(self,'disabled')
            elif role=='primary':color=QColor(palette_for(self)['on_accent'])
            elif role=='soft':color=paint_color(self,'selected_text')
            elif role=='danger':color=self.palette().color(self.foregroundRole())
            else:color=paint_color(self,'icon')
            signature=(glyph,color.rgba())
            if getattr(self,'_icon_signature',None)!=signature:
                from .widgets import icon
                self._icon_signature=signature;self.setIcon(icon(glyph,color))
        option = QStyleOptionButton()
        self.initStyleOption(option)
        if self.property('settingAction'):
            p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.isEnabled() and self.hover_amount:
                fill=paint_color(self,'hover');fill.setAlpha(round(22*self.hover_amount*surface_opacity(config_for(self))))
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(fill);p.drawRoundedRect(QRectF(self.rect()).adjusted(1,2,-1,-2),corner(self,7),corner(self,7))
            color=option.palette.color(self.foregroundRole());p.setPen(color);p.setFont(self.font())
            reserve=26 if not self.icon().isNull() else 0;rect=QRectF(self.rect()).adjusted(8,0,-8,0)
            text=QFontMetrics(self.font()).elidedText(self.text(),Qt.TextElideMode.ElideRight,max(0,int(rect.width()-reserve)))
            if reserve:
                x=int(rect.right()-QFontMetrics(self.font()).horizontalAdvance(text)-26)
                self.icon().paint(p,x,int(rect.center().y()-9),18,18)
            p.drawText(rect,Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,text)
            if self.hasFocus() and option.state & QStyle.StateFlag.State_KeyboardFocusChange:
                focus=QColor(color);focus.setAlpha(90);p.setPen(QPen(focus,1));p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(self.rect()).adjusted(2,2,-2,-2),corner(self,7),corner(self,7))
            p.end();return
        native = QStylePainter(self)
        native.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Scale the visual button as one unit; its layout and hit area stay fixed.
        scale = 1.0 - .025 * self.press_amount
        center = QRectF(self.rect()).center()
        native.translate(center)
        native.scale(scale, scale)
        native.translate(-center)
        option.state &= ~QStyle.StateFlag.State_Sunken
        native.drawControl(QStyle.ControlElement.CE_PushButtonBevel, option)
        native.drawControl(QStyle.ControlElement.CE_PushButtonLabel, option)
        config = config_for(self)
        factor = surface_opacity(config)
        radius = corner(self, 7)
        if self.isEnabled() and role == 'primary':
            sheen = QLinearGradient(0, 0, 0, self.height())
            sheen.setColorAt(0, QColor(255, 255, 255, round(38 * factor)))
            sheen.setColorAt(.45, QColor(255, 255, 255, 0))
            native.setPen(Qt.PenStyle.NoPen)
            native.setBrush(sheen)
            native.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), radius, radius)
        if self.isEnabled() and (self.hover_amount > 0 or self.press_amount > 0):
            native.setPen(Qt.PenStyle.NoPen)
            if role == 'primary':
                dark_ink = palette_for(self)['on_accent'] != '#ffffff'
                tint = QColor(0, 0, 0) if dark_ink else QColor(255, 255, 255)
                tint.setAlpha(round(255 * (.055 * self.hover_amount + .06 * self.press_amount) * factor))
            elif role == 'soft':
                tint = paint_color(self, 'hover')
                tint.setAlpha(round(255 * (.085 * self.hover_amount + .05 * self.press_amount) * factor))
            else:
                dark = appearance_values(config)['color_mode'] == 'dark'
                tint = QColor(255, 255, 255) if dark else QColor(0, 0, 0)
                tint.setAlpha(round(255 * (.065 * self.hover_amount + .045 * self.press_amount) * factor))
            native.setBrush(tint)
            native.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), radius, radius)
        if self.hasFocus() and option.state & QStyle.StateFlag.State_KeyboardFocusChange:
            focus=QColor(effective_accent(config));focus.setAlpha(round(180*factor))
            native.setPen(QPen(focus,1));native.setBrush(Qt.BrushStyle.NoBrush)
            native.drawRoundedRect(QRectF(self.rect()).adjusted(1.5,1.5,-1.5,-1.5),radius,radius)
        native.end()


def apply_motion_preferences(window):
    if motion_enabled(window):
        return
    for controller in window.findChildren(SelectionRail):
        controller.settle_motion()
    for widget in window.findChildren(QWidget):
        settle = getattr(widget, 'settle_motion', None)
        if settle:
            settle()
