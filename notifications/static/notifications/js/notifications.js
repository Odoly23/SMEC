// Navbar bell: poll the unread count every 5 seconds, and load the latest items when opened.
$(function () {
    var $bell = $("#notifDropdown");
    if (!$bell.length) {
        return;
    }
    var badgeUrl = $bell.data("badge-url");
    var latestUrl = $bell.data("latest-url");
    var emptyText = $bell.data("empty-text");

    function refreshBadge() {
        $.get(badgeUrl, function (data) {
            var count = data.value;
            $("#notifbadge").text(count > 99 ? "99+" : (count > 0 ? String(count) : ""));
        });
    }

    function renderLatest(items) {
        var $list = $("#notifList").empty();
        if (!items.length) {
            $list.append($("<span>").addClass("dropdown-item-text text-muted").text(emptyText));
            return;
        }
        items.forEach(function (item) {
            var $link = $("<a>").addClass("dropdown-item" + (item.is_read ? "" : " font-weight-bold"))
                .attr("href", item.open_url);
            $link.append($("<div>").text(item.title));
            $link.append($("<small>").addClass("text-muted").text(item.message + " · " + item.time));
            $list.append($link);
        });
    }

    refreshBadge();
    setInterval(refreshBadge, 5000);

    $bell.on("click", function () {
        $.get(latestUrl, function (data) {
            renderLatest(data.results);
        });
    });
});
