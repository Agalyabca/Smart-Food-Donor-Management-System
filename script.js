document.addEventListener("DOMContentLoaded", function () {

    const forms = document.querySelectorAll("form");

    forms.forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const role = form.querySelector(
                'select[name="role"]'
            );

            if (role && role.value === "") {

                event.preventDefault();

                alert("Please select Donor or NGO.");

            }

        });

    });

});