import assert from 'node:assert/strict';
import test from 'node:test';
import { ChatController } from '../../frontend/js/chat_controller.js';
import { escapeHtml, safeUrl, sourceItemHtml } from '../../frontend/js/html.js';

test('escapes everything that can leave text or an attribute', () => {
    assert.equal(escapeHtml(`<img src=x onerror="a('b')">&`), '&lt;img src=x onerror=&quot;a(&#39;b&#39;)&quot;&gt;&amp;');
    assert.equal(escapeHtml(undefined), '');
});

test('only http and https links survive', () => {
    assert.equal(safeUrl('https://example.com/a?b=1&c=2'), 'https://example.com/a?b=1&amp;c=2');
    for (const bad of ['javascript:alert(1)', 'data:text/html,x', '/relative', '', null]) assert.equal(safeUrl(bad), '');
    assert.doesNotMatch(safeUrl('https://example.com/"onmouseover="x'), /"/);
});

test('a web source cannot add markup through its title, name, date or link', () => {
    const evil = '<img src=x onerror=alert(1)>';
    const html = sourceItemHtml({ url: 'https://news.example/fire', title: evil, source: evil, date: evil });
    assert.doesNotMatch(html, /<img/);
    assert.match(html, /href="https:\/\/news\.example\/fire"/);
    assert.doesNotMatch(sourceItemHtml({ url: 'javascript:alert(1)', title: 'x', source: 'y' }), /href/);
});

test('answers keep their formatting but not raw HTML', () => {
    const render = (text) => ChatController.prototype.renderMarkdown.call(null, text);
    assert.equal(render("**Brazil's** fires"), '<strong>Brazil&#39;s</strong> fires');
    assert.match(render('[report](https://example.com/r)'), /<a href="https:\/\/example\.com\/r"/);
    assert.doesNotMatch(render('<script>alert(1)</script>[x](https://e.com/"onclick="y)'), /<script|"onclick="/);
});
