(require 'ox-publish)

(defun aiida-eon-publish-with-pandoc ()
  (let ((base (expand-file-name "orgmode" default-directory))
        (out-root (expand-file-name "source" default-directory))
        (lua-filter (expand-file-name "links.lua" default-directory)))
    (dolist (org-file (directory-files-recursively base "\\.org\\'"))
      (let* ((rel (file-relative-name org-file base))
             (rst-file
              (expand-file-name
               (concat (file-name-sans-extension rel) ".rst")
               out-root)))
        (make-directory (file-name-directory rst-file) t)
        (unless (= 0 (call-process "pandoc" nil "*aiida-eon-pandoc*" t
                                   "--from=org" "--to=rst"
                                   "--standalone" "--wrap=none"
                                   "--lua-filter" lua-filter
                                   org-file "-o" rst-file))
          (with-current-buffer "*aiida-eon-pandoc*"
            (princ (buffer-string)))
          (error "pandoc failed for %s" org-file))))))

(if (require 'ox-rst nil t)
    (progn
      (setq org-publish-project-alist
            '(("aiida-eon-sphinx-rst"
               :base-directory "./orgmode/"
               :base-extension "org"
               :publishing-directory "./source/"
               :publishing-function org-rst-publish-to-rst
               :recursive t
               :headline-levels 4
               :with-author nil
               :with-toc nil
               :section-numbers nil)))
      (org-publish "aiida-eon-sphinx-rst" t))
  (aiida-eon-publish-with-pandoc))
