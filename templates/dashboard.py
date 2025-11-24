{% extends "base.html" %}
{% block content %}
<div class="header">
    <h1>Your Game Library</h1>
    <a href="{{ url_for('add_game') }}" class="btn-add">+ Add Game</a>
</div>

<section>
    <h2>Played</h2>
    {% for game in played %}
    <div class="game-card">
        <h3>{{ game.title }}</h3>
        <p>Platform: {{ game.platform }}</p>
        <p>Rating: {% for i in range(game.rating or 0) %}★{% endfor %}</p>
        {% if game.notes %}<p class="notes">{{ game.notes }}</p>{% endif %}
        <div class="actions">
            <a href="{{ url_for('edit_game', game_id=game.id) }}">Edit</a>
            <form method="POST" action="{{ url_for('delete_game', game_id=game.id) }}" style="display:inline;">
                <button type="submit" onclick="return confirm('Delete this game?')">Delete</button>
            </form>
        </div>
    </div>
    {% else %}
    <p>No games played yet.</p>
    {% endfor %}
</section>

<!-- Repeat for Playing and Plan sections (omitted for brevity) -->
{% endblock %}