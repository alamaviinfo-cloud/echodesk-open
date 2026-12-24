<template>
  <div class="cam-field cam-auth text-foreground antialiased">
    <AuthCamBrand />

    <div class="cam-auth-side">
      <!-- In the flow, above the card: on a phone a long form pushes a corner switch under the card. -->
      <div class="cam-auth-sheet">
        <div class="cam-auth-locale"><AuthLocaleSwitch /></div>
        <slot />
      </div>
    </div>
  </div>
</template>
