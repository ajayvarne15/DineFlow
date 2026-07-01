// ================================
// DineFlow V2 Script
// ================================

// Cart object
let cart = JSON.parse(localStorage.getItem("cart")) || {};

// Restore cart when page loads
window.onload = function () {
    updateCart();
};

// ----------------------------
// Add to Cart
// ----------------------------

function addCart(name, price) {

    if (cart[name]) {
        cart[name].qty += 1;
    } else {
        cart[name] = {
            price: price,
            qty: 1
        };
    }

    updateCart();
}

// ----------------------------
// Increase Quantity
// ----------------------------

function increase(name) {

    cart[name].qty++;

    updateCart();
}

// ----------------------------
// Decrease Quantity
// ----------------------------

function decrease(name) {

    cart[name].qty--;

    if (cart[name].qty <= 0) {
        delete cart[name];
    }

    updateCart();
}

// ----------------------------
// Remove Item
// ----------------------------

function removeItem(name) {

    delete cart[name];

    updateCart();
}

// ----------------------------
// Update Cart
// ----------------------------

function updateCart() {

    let cartItems = document.getElementById("cart-items");

    if (!cartItems) return;

    cartItems.innerHTML = "";

    let totalItems = 0;
    let totalPrice = 0;

    for (let name in cart) {

        let item = cart[name];

        totalItems += item.qty;
        totalPrice += item.qty * item.price;

        cartItems.innerHTML += `

<div class="cart-row">

<div>

<strong>${name}</strong><br>

₹${item.price}

</div>

<div class="qty">

<button onclick="decrease('${name}')">-</button>

<span>${item.qty}</span>

<button onclick="increase('${name}')">+</button>

</div>

<div>

<button onclick="removeItem('${name}')">

❌

</button>

</div>

</div>

<hr>

`;

    }

    if (totalItems === 0) {

        cartItems.innerHTML = "<p>No food added.</p>";

    }

    document.getElementById("count").innerHTML = totalItems;
    document.getElementById("count2").innerHTML = totalItems;

    document.getElementById("total").innerHTML = totalPrice;
    document.getElementById("total2").innerHTML = totalPrice;

    // Save
    localStorage.setItem("cart", JSON.stringify(cart));
    localStorage.setItem("total", totalPrice);
}

// ----------------------------
// Search
// ----------------------------

function searchFood() {

    let value = document
        .getElementById("search")
        .value
        .toLowerCase();

    let cards = document.querySelectorAll(".food-card");

    cards.forEach(function(card){

        let name = card.dataset.name;

        if(name.includes(value)){

            card.style.display = "block";

        }else{

            card.style.display = "none";

        }

    });

}

// ----------------------------
// Filter
// ----------------------------

function filterFood(category){

    let cards = document.querySelectorAll(".food-card");

    cards.forEach(function(card){

        if(category === "all"){

            card.style.display = "block";

        }

        else if(card.dataset.category === category){

            card.style.display = "block";

        }

        else{

            card.style.display = "none";

        }

    });

}

// ----------------------------
// Clear Cart
// ----------------------------

function clearCart(){

    cart = {};

    updateCart();

}

// ----------------------------
// Checkout
// ----------------------------

function prepareCheckout(){

    localStorage.setItem("cart", JSON.stringify(cart));

    let total = document.getElementById("total2").innerHTML;

    localStorage.setItem("total", total);

}